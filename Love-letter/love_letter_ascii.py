#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Created by: Neutron.py
# Instagram: @neutron.py
# GitHub: github.com/Biswajit-sahoo-code
# Original project – Please credit the creator.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
love_letter_ascii.py
====================
Turns ONE photo into a portrait that is written entirely out of the words
"I love you" in 50+ languages (a text-mosaic / "ASCII" portrait) and renders a
22-second vertical video (720x1280) of it.  The WHOLE photo is used - nothing is cropped.

WHAT HAPPENS IN THE VIDEO (seconds)
-----------------------------------
   0 -  4.8   a giant glowing "I love you" (Gujarati / English / Telugu); the camera pulls back through a
              cloud of words. The portrait is already hidden inside the words (bright areas = heavier,
              brighter words), so it simply appears as the camera zooms out - the colours then settle to
              the TRUE colours of the photo.
 4.8 -  6     the full portrait.
   6 - 16     a cursor visits  eye -> lips -> earring -> hair. The camera glides in (~3x) and a lens follows
              the cursor: the words under it grow, take a glowing colour and drift outward. A small tag
              names the language of the word under the cursor. (15 - 16.8: a soft bokeh / defocus moment)
  16 - 19.4   the camera pulls back out to the full portrait while the captions appear.
19.4 - 22     the video dives back into the giant "I love you" - so it loops seamlessly.
Below the picture: a caption and a code window that "types" itself in sync with the video.

HOW IT WORKS (the short version)
--------------------------------
 1. Mosaic   : ~6,000 words are placed row by row over the photo. Dark photo areas get light, dim words,
               bright areas get bold, bright words.  Two big images are made: A = pastel cloud,
               B = portrait in the photo's colours (+ mip pyramids so zooming never shimmers).
 2. Camera   : waypoints in time; zoom and pan are one smooth motion (the zoom target stays anchored).
 3. Lens     : around the cursor each word is redrawn from a cached sprite, bigger and tinted - always
               crisp, because every word is scaled with sub-pixel accuracy.
 4. Frames   : stage -> overlay (cursor, tooltip, captions, HUD) -> code window -> piped to ffmpeg.

INSTALL
-------
    pip install -r requirements.txt          (and install ffmpeg - see README.md)

RUN
---
    python love_letter_ascii.py --photo my_photo.jpg --out love_letter.mp4

USEFUL OPTIONS  (python love_letter_ascii.py --help  shows all of them)
-----------------------------------------------------------------------
  --row 22          text row height in mosaic px (smaller = denser text, more words)
  --world 5400      mosaic HEIGHT in px (width follows the photo); bigger = crisper zoom, more RAM
  --eye 0.28,0.29   camera stops as fractions of the photo (also --lips, --earring, --hair)
  --still out.png   also save the portrait (photo colours) as an image
  --audio music.mp3 optional soundtrack
  --frames 90       render only the first N frames (quick test)
  --snap 3.5,9      save single frames at those seconds as PNG and exit
  --no-seg          do not dim the background
"""
# Standard library:  argparse = command-line options, math / random = maths & randomness, re = regex,
# shutil / subprocess = find & run ffmpeg, urllib = download fonts, functools.lru_cache = memoise, pathlib = file paths
import argparse
import math
import os
import random
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from functools import lru_cache
from pathlib import Path

# Third-party:  OpenCV (image warps / blur / segmentation), NumPy (fast arrays), Pillow (text rendering)
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, features

try:
    # fontTools is only used to ask a font file which characters (glyphs) it really contains
    from fontTools.ttLib import TTFont
except ImportError:                                    # pragma: no cover
    sys.exit("Please run:  pip install fonttools")

# ----------------------------------------------------------------------------
# constants
# ----------------------------------------------------------------------------
# Output video size: 720 x 1280 (9:16 - the Reels / Shorts / Status format)
VID_W, VID_H = 720, 1280          # final video size (portrait / reels)
VW, VH = 720, 880                 # the "stage" at the top of the video (tall enough for a whole portrait photo)
# Frames per second of the output video
FPS = 30
# All timings (seconds) in this file are written for a 22 s video; --duration rescales them
REF_DURATION = 22.0               # the timeline below is written for 22 s
# Folder of this script. Downloaded fonts are cached in ./fonts next to it
HERE = Path(__file__).resolve().parent
FONT_DIR = HERE / "fonts"
# RAQM = correct text shaping for Indic / Arabic scripts. Falls back to BASIC if Pillow was built without libraqm
LAYOUT = ImageFont.Layout.RAQM if features.check("raqm") else ImageFont.Layout.BASIC

# features of THE PHOTO as fractions (x, y) of the FULL photo - nothing is cropped
# (override with --eye 0.28,0.29  --lips ...  --earring ...  --hair ... for another photo)
# The camera stops. Each value is (x, y) as a FRACTION of the photo: (0,0) = top-left, (1,1) = bottom-right.
FEATURES = {"eye": (.283, .293), "lips": (.404, .421), "earring": (.175, .431), "hair": (.20, .64)}

# ----------------------------------------------------------------------------
# "I love you" in many languages   (name, text, script)
# ----------------------------------------------------------------------------
# Every entry:  (name shown in the tooltip,  the phrase "I love you",  script name used to choose a font)
LANGS = [
    ("ENGLISH", "I love you", "latin"), ("HINDI", "मुझे तुमसे प्यार है", "devanagari"),
    ("BENGALI", "আমি তোমাকে ভালোবাসি", "bengali"), ("GUJARATI", "હું તને પ્રેમ કરું છું", "gujarati"),
    ("TELUGU", "నేను నిన్ను ప్రేమిస్తున్నాను", "telugu"), ("TAMIL", "நான் உன்னை காதலிக்கிறேன்", "tamil"),
    ("KANNADA", "ನಾನು ನಿನ್ನನ್ನು ಪ್ರೀತಿಸುತ್ತೇನೆ", "kannada"), ("MALAYALAM", "ഞാൻ നിന്നെ സ്നേഹിക്കുന്നു", "malayalam"),
    ("MARATHI", "मी तुझ्यावर प्रेम करतो", "devanagari"), ("PUNJABI", "ਮੈਂ ਤੈਨੂੰ ਪਿਆਰ ਕਰਦਾ ਹਾਂ", "gurmukhi"),
    ("ODIA", "ମୁଁ ତୁମକୁ ଭଲ ପାଏ", "odia"), ("URDU", "میں تم سے پیار کرتا ہوں", "arabic"),
    ("NEPALI", "म तिमीलाई माया गर्छु", "devanagari"), ("SINHALA", "මම ඔබට ආදරෙයි", "sinhala"),
    ("ARABIC", "أحبك", "arabic"), ("PERSIAN", "دوستت دارم", "arabic"), ("HEBREW", "אני אוהב אותך", "hebrew"),
    ("THAI", "ฉันรักเธอ", "thai"), ("JAPANESE", "愛してる", "cjk"), ("CHINESE", "我爱你", "cjk"),
    ("KOREAN", "사랑해", "cjk"), ("VIETNAMESE", "Anh yêu em", "latin"), ("INDONESIAN", "Aku cinta kamu", "latin"),
    ("FILIPINO", "Mahal kita", "latin"), ("MALAY", "Saya cintakan awak", "latin"), ("SWAHILI", "Nakupenda", "latin"),
    ("FRENCH", "Je t'aime", "latin"), ("SPANISH", "Te quiero", "latin"), ("PORTUGUESE", "Eu te amo", "latin"),
    ("ITALIAN", "Ti amo", "latin"), ("GERMAN", "Ich liebe dich", "latin"), ("DUTCH", "Ik hou van jou", "latin"),
    ("SWEDISH", "Jag älskar dig", "latin"), ("NORWEGIAN", "Jeg elsker deg", "latin"), ("DANISH", "Jeg elsker dig", "latin"),
    ("FINNISH", "Rakastan sinua", "latin"), ("POLISH", "Kocham cię", "latin"), ("CZECH", "Miluji tě", "latin"),
    ("HUNGARIAN", "Szeretlek", "latin"), ("ROMANIAN", "Te iubesc", "latin"), ("TURKISH", "Seni seviyorum", "latin"),
    ("GREEK", "Σ' αγαπώ", "greek"), ("RUSSIAN", "Я тебя люблю", "cyrillic"), ("UKRAINIAN", "Я тебе кохаю", "cyrillic"),
    ("CROATIAN", "Volim te", "latin"), ("ALBANIAN", "Të dua", "latin"), ("WELSH", "Dwi'n dy garu", "latin"),
    ("IRISH", "Tá grá agam duit", "latin"), ("ICELANDIC", "Ég elska þig", "latin"), ("HAWAIIAN", "Aloha au iā ʻoe", "latin"),
    ("ARMENIAN", "Ես քեզ սիրում եմ", "armenian"), ("GEORGIAN", "მიყვარხარ", "georgian"), ("AMHARIC", "እወድሃለሁ", "ethiopic"),
    ("BASQUE", "Maite zaitut", "latin"), ("CATALAN", "T'estimo", "latin"), ("ESPERANTO", "Mi amas vin", "latin"),
    ("LATVIAN", "Es tevi mīlu", "latin"), ("ESTONIAN", "Ma armastan sind", "latin"), ("MALTESE", "Inħobbok", "latin"),
]
PASTELS = [330, 45, 265, 190, 150, 10, 215, 28]        # hues used for the "cloud" / per-language colours

# ----------------------------------------------------------------------------
# fonts
# ----------------------------------------------------------------------------
# Font search lists. Each list has paths for Linux / Windows / macOS - the FIRST file that exists
# AND contains every glyph of the phrase is used.
_G = "/usr/share/fonts/truetype/google-fonts/ofl"
# Serif fonts for Latin / Cyrillic / Greek words (Crimson Text is a Garamond-style serif)
SERIF = [f"{_G}/crimsontext/CrimsonText-Regular.ttf", f"{_G}/cardo/Cardo-Regular.ttf",
         "/usr/share/fonts/truetype/freefont/FreeSerif.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
         "C:/Windows/Fonts/georgia.ttf", "C:/Windows/Fonts/times.ttf",
         "/System/Library/Fonts/Supplemental/Georgia.ttf", "/System/Library/Fonts/Supplemental/Times New Roman.ttf"]
# Broad-coverage fallbacks for scripts such as Indic, Arabic, Hebrew, Thai ...
WIDE = ["/usr/share/fonts/truetype/freefont/FreeSerif.ttf", "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
        "C:/Windows/Fonts/Nirmala.ttc", "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf", "/Library/Fonts/Arial Unicode.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
# Chinese / Japanese / Korean fonts
CJK = ["/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
       "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/YuGothM.ttc", "C:/Windows/Fonts/malgun.ttf",
       "C:/Windows/Fonts/msgothic.ttc", "/System/Library/Fonts/PingFang.ttc",
       "/System/Library/Fonts/AppleSDGothicNeo.ttc", "/System/Library/Fonts/Hiragino Sans GB.ttc"]
# script  ->  Google "Noto Sans" family. Downloaded automatically (once) if no installed font works.
NOTO_NAMES = {"telugu": "NotoSansTelugu", "kannada": "NotoSansKannada", "malayalam": "NotoSansMalayalam",
              "tamil": "NotoSansTamil", "gujarati": "NotoSansGujarati", "bengali": "NotoSansBengali",
              "devanagari": "NotoSansDevanagari", "gurmukhi": "NotoSansGurmukhi", "sinhala": "NotoSansSinhala",
              "odia": "NotoSansOriya", "thai": "NotoSansThai", "arabic": "NotoSansArabic", "hebrew": "NotoSansHebrew",
              "armenian": "NotoSansArmenian", "georgian": "NotoSansGeorgian", "ethiopic": "NotoSansEthiopic"}
# Where the Noto font files are downloaded from ({n} = family, {w} = weight)
NOTO_URL = ("https://raw.githubusercontent.com/notofonts/notofonts.github.io/main/fonts/"
            "{n}/hinted/ttf/{n}-{w}.ttf")
# the Latin serif (Crimson Text) looks small next to the others, so it gets a bigger scale
SIZE_SCALE = {"latin": 1.14, "cyrillic": 1.0, "greek": 1.0, "cjk": 0.92, "arabic": 0.95, "tamil": 0.86,
              "malayalam": 0.84, "telugu": 0.86, "kannada": 0.86, "sinhala": 0.86, "gujarati": 0.9,
              "bengali": 0.9, "odia": 0.86, "thai": 0.95, "devanagari": 0.92, "gurmukhi": 0.9}


@lru_cache(None)
def _cmap(path):
    """Set of Unicode code points that a font file supports (cached)."""
    try:
        return set(TTFont(path, fontNumber=0, lazy=True).getBestCmap().keys())
    except Exception:
        return set()


def covers(path, text):
    """True if the font contains a glyph for every character of `text`."""
    cm = _cmap(path)
    return bool(cm) and all(ord(c) in cm or c.isspace() for c in text)


@lru_cache(None)
def get_font(path, size):
    """Load a font at a given size. Cached, so each (file, size) pair is only loaded once."""
    return ImageFont.truetype(path, int(size), layout_engine=LAYOUT)


def ui_font(cands, size):
    """First existing font file from `cands`; if none exists use Pillow's built-in font."""
    for p in cands:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)


def _noto(name, weight):
    """Noto Sans <script> in the given weight, downloaded once into ./fonts"""
    dst = FONT_DIR / f"{name}-{weight}.ttf"
    if dst.exists():
        return str(dst)
    try:
        FONT_DIR.mkdir(exist_ok=True)
        print(f"   downloading {name}-{weight} ...")
        urllib.request.urlretrieve(NOTO_URL.format(n=name, w=weight), dst)
        return str(dst)
    except Exception:
        if dst.exists():
            dst.unlink()
        return None


@lru_cache(None)
def weight_variants(path):
    """(regular, medium, bold) files of the same family - real weights look far better than faked strokes"""
    p = Path(path)
    name = p.name
    # Look for a sibling file in the same folder; Noto weights are downloaded on demand
    def find(*alts):
        for a in alts:
            q = p.with_name(a)
            if q.exists():
                return str(q)
            if FONT_DIR in q.parents and a.startswith("NotoSans"):
                got = _noto(a.split("-")[0], a.split("-")[1].split(".")[0])
                if got:
                    return got
        return None
    # Find the heavier weights that belong to the same family (SemiBold / Medium and Bold)
    if "-Regular." in name:
        stem, ext = name.split("-Regular.")
        mid = find(f"{stem}-SemiBold.{ext}", f"{stem}-Medium.{ext}")
        bold = find(f"{stem}-Bold.{ext}")
    elif name == "FreeSerif.ttf":
        mid, bold = None, find("FreeSerifBold.ttf")
    else:
        mid = bold = None
    return (path, mid or path, bold or mid or path)


def find_font(text, script):
    """first font that really contains every glyph of `text` (Noto Sans for non-Latin scripts, downloaded if needed)"""
    # Fonts already downloaded into ./fonts
    local = sorted(str(p) for p in FONT_DIR.glob("*-Regular.ttf")) if FONT_DIR.exists() else []
    # For non-Latin scripts try Noto Sans first (clean, consistent look)
    if script in NOTO_NAMES:
        got = _noto(NOTO_NAMES[script], "Regular")
        if got and covers(got, text):
            return got
    # Otherwise try the system fonts in order and keep the first one that covers the phrase
    pool = (CJK if script == "cjk" else []) + SERIF + local + WIDE + CJK
    for p in pool:
        if os.path.exists(p) and covers(p, text):
            return p
    return None


# ----------------------------------------------------------------------------
# small helpers
# ----------------------------------------------------------------------------
def smooth(x):
    """Smoothstep:  0 -> 0, 1 -> 1, with zero slope at both ends. The basis of every ease / fade in this file."""
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def hsv2rgb(h, s, v):
    """Colour from hue (degrees), saturation and value (0..1) -> RGB floats 0..1."""
    import colorsys
    r, g, b = colorsys.hsv_to_rgb((h % 360) / 360.0, s, v)
    return np.array([r, g, b], np.float32)


def interp_keys(keys, t):
    """Value at time t from a list of (time, value) keyframes, eased with smoothstep between neighbours."""
    if t <= keys[0][0]:
        return np.array(keys[0][1], float)
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            x = float(smooth((t - t0) / (t1 - t0)))
            return np.array(v0, float) * (1 - x) + np.array(v1, float) * x
    return np.array(keys[-1][1], float)


def fade(t, a, b, d=0.35):
    """1 between a..b with soft edges of length d"""
    return float(smooth((t - a) / d) * (1 - smooth((t - (b - d)) / d)))


# ----------------------------------------------------------------------------
# photo handling: person mask (to dim the background) + colour toning
# ----------------------------------------------------------------------------
def load_photo(path):
    """Read the photo exactly as it is (BGR). It is never cropped - the whole picture is used."""
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        sys.exit(f"cannot read photo: {path}")
    return img                                   # the FULL photo, any aspect ratio


def person_mask(img, use_seg=True):
    """Soft 0..255 mask of the person (GrabCut seeded with rough regions); falls back to a soft ellipse."""
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # Fallback mask: a soft ellipse in the middle of the frame (used if segmentation fails or is disabled)
    ell = np.clip(1.25 - np.hypot((xx - w * .45) / (w * .62), (yy - h * .55) / (h * .70)), 0, 1)
    fallback = (np.clip(ell * 2.2, 0, 1) * 255).astype(np.uint8)
    if not use_seg:
        return fallback
    try:
        # GrabCut seeds. PR_ = "probably", plain = "sure".  FGD = person, BGD = background.
        m = np.full((h, w), cv2.GC_PR_BGD, np.uint8)
        cv2.ellipse(m, (int(w * .42), int(h * .50)), (int(w * .50), int(h * .55)), 0, 0, 360, cv2.GC_PR_FGD, -1)   # hair + body
        m[int(h * .62):, :] = cv2.GC_PR_FGD
        cv2.ellipse(m, (int(w * .40), int(h * .355)), (int(w * .21), int(h * .17)), 0, 0, 360, cv2.GC_FGD, -1)    # face
        m[:int(h * .46), int(w * .85):] = cv2.GC_BGD                       # plants / lamp / shelf on the right
        m[:int(h * .17), :int(w * .07)] = cv2.GC_BGD                       # curtain, top-left corner
        # GrabCut runs on a small copy of the photo (fast); the result is scaled back up afterwards
        gw, gh = 400, max(64, int(400 * h / w))
        sm = cv2.resize(img, (gw, gh))
        ms = cv2.resize(m, (gw, gh), interpolation=cv2.INTER_NEAREST)
        cv2.grabCut(sm, ms, None, np.zeros((1, 65)), np.zeros((1, 65)), 6, cv2.GC_INIT_WITH_MASK)
        seg = cv2.resize(((ms == 1) | (ms == 3)).astype(np.uint8) * 255, (w, h))
        seg[int(h * .86):, :] = 255                                        # the bottom of the frame is always person
        # Soften the mask edge. If the mask looks broken (almost empty) use the fallback ellipse instead
        seg = cv2.GaussianBlur(seg, (0, 0), 7)
        return seg if seg.mean() > 40 else fallback
    except Exception as e:
        print("   segmentation failed, using vignette:", e)
        return fallback


def tone_photo(img):
    """CLAHE + vibrance so the colours really pop through the words"""
    # 1) local contrast (CLAHE) on the lightness channel only - colours stay untouched
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    lab[..., 0] = cv2.createCLAHE(1.4, (8, 8)).apply(lab[..., 0])
    out = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
    # 2) a little extra saturation + gamma so the colours survive being drawn as thin text
    hsv = cv2.cvtColor(out, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[..., 1] = np.clip(hsv[..., 1] * 1.28 + 4, 0, 255)
    hsv[..., 2] = 255 * (hsv[..., 2] / 255) ** 0.95
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)


# ----------------------------------------------------------------------------
# the word mosaic
# ----------------------------------------------------------------------------
SPR = 2.0            # sprite scale of the crisp word-lens


class Mosaic:
    """Everything that depends on the photo.

    It lays ~6,000 words ("I love you" in many languages) over the picture and makes two big images:
      A = the pastel word CLOUD (each language has its own colour, brightness follows the photo)
      B = the PORTRAIT in the photo's true colours
    and a mip pyramid of each, so the camera can zoom smoothly without shimmering."""
    def __init__(self, photo_path, H, row_h, seed, use_seg):
        """photo_path : the photo
        H          : mosaic height in pixels (the width follows the photo's aspect ratio; bigger = crisper zoom)
        row_h      : height of one text row in pixels (smaller = denser text, more words)
        seed       : random seed - the same seed always gives the same word layout
        use_seg    : dim the background using the person mask"""
        rng = random.Random(seed)
        # ---- fonts / usable languages
        self.langs = []
        for name, text, script in LANGS:
            fp = find_font(text, script)
            if fp is None:
                print(f"   skipping {name} (no font with its glyphs)")
                continue
            self.langs.append(dict(name=name, text=text, script=script, font=fp, fonts=weight_variants(fp)))
        if not self.langs:
            sys.exit("no usable fonts found")
        # Give every language its own pastel hue (shuffled, plus a small random shift)
        hues = PASTELS[:]
        rng.shuffle(hues)
        for i, L in enumerate(self.langs):
            L["rgb"] = tuple(int(255 * c) for c in hsv2rgb(hues[i % len(hues)] + rng.uniform(-16, 16), .55, 1.0))
        # English is picked 6x more often than any other language, so it is the most common word
        weights = [6 if L["name"] == "ENGLISH" else 1 for L in self.langs]

        # ---- the photo: person mask + toned colours (brightness picks the font weight)
        photo = load_photo(photo_path)
        W = int(round(H * photo.shape[1] / photo.shape[0]))          # world width follows the photo's aspect ratio
        self.W, self.H = W, H
        seg = cv2.resize(person_mask(photo, use_seg), (W, H), interpolation=cv2.INTER_LINEAR)
        toned = cv2.resize(tone_photo(photo), (W, H), interpolation=cv2.INTER_CUBIC)
        # "Ink" map: how bright / heavy the text should be at every spot (0 = dark, 1 = bright). Uses the photo's
        # brightness, the person mask (background is dimmed) and the vertical shade (calmer dress).
        g = (toned.astype(np.float32) @ np.array([.299, .587, .114], np.float32)) / 255
        v = np.arange(H, dtype=np.float32) / H
        shade = (1 - .45 * smooth((v - .70) / .25))[:, None]                  # calmer dress, brightest face
        g = ((.10 + .90 * g) ** 1.15) * (.12 + .88 * seg.astype(np.float32) / 255) * shade
        # A small copy of the ink map is enough for looking up values while placing words
        ink = cv2.resize(g, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        del g

        # ---- lay out the words row by row (tight leading, like the reference)
        # The portrait lives INSIDE the text at every scale: bright photo areas = heavier, brighter words,
        # dark areas = lighter, dimmer words. Zooming out simply lets the eye resolve it.
        A = Image.new("RGB", (W, H), (0, 0, 0))     # pastel cloud (per-language colour), brightness follows the photo
        Mb = Image.new("L", (W, H), 0)              # coverage of the portrait text (same words, same weights)
        dA, dM = ImageDraw.Draw(A), ImageDraw.Draw(Mb)
        X, Y, Wd, LI, SZ, WT = [], [], [], [], [], []
        # Place the words row by row, left to right, top to bottom
        for r in range(int(H / row_h) + 1):
            # Baseline (bottom line of the letters) of this row
            y = int((r + .82) * row_h)
            # Start a little off-screen (random) so the rows do not line up on the left edge
            x = -rng.randint(0, 200)
            while x < W:
                # Pick a random language (English is weighted higher)
                li = rng.choices(range(len(self.langs)), weights)[0]
                L = self.langs[li]
                cxm = int(np.clip((x + 60) / 4, 0, W // 4 - 1))
                cym = int(np.clip((y - row_h * .3) / 4, 0, H // 4 - 1))
                # How bright is the photo at this spot?
                tone = float(ink[cym, cxm])
                # Font WEIGHT follows the photo: dark -> regular (0), medium tone -> medium (1), bright -> bold (2)
                wt = 0 if tone < .30 else (1 if tone < .58 else 2)
                # Font size: per-script scale + small random variation (bold words are slightly larger)
                size = max(8, round(row_h * SIZE_SCALE.get(L["script"], 1.0) * rng.choice([.94, 1, 1, 1.06]) * (1.06 if wt == 2 else 1)))
                # The word's width always uses the MEDIUM weight, so the layout is the same whatever the weight
                f_mid = get_font(L["fonts"][1], size)
                f_wt = get_font(L["fonts"][wt], size)
                w = f_mid.getlength(L["text"])
                # Brightness of this word in the pastel cloud also follows the photo - so the face is already hidden
                # inside the cloud and simply becomes visible when the camera pulls back
                bright = float(np.clip(.16 + 1.05 * tone, .20, 1.0)) * rng.uniform(.88, 1.0)
                col = tuple(int(c * bright) for c in L["rgb"])
                # Draw each word twice: coloured onto image A (cloud) and as white coverage onto the mask used for the portrait
                dA.text((x, y), L["text"], font=f_wt, fill=col, anchor="ls")
                dM.text((x, y), L["text"], font=f_wt, fill=255, anchor="ls")
                # Remember the word (position, language, size, weight) - the cursor lens needs it later
                X.append(x); Y.append(y); Wd.append(w); LI.append(li); SZ.append(size); WT.append(wt)
                # Small random gap before the next word
                x += w + rng.randint(int(row_h * .15), int(row_h * .40))
        self.row_h = row_h
        # Store the word list as NumPy arrays:  wx / wy = left & baseline position, ww = width,
        # wli = language index, wsz = font size, wwt = weight, wcx / wcy = centre of each word
        self.wx, self.wy, self.ww = (np.array(a, np.float32) for a in (X, Y, Wd))
        self.wli, self.wsz, self.wwt = (np.array(a, np.int32) for a in (LI, SZ, WT))
        self.wcx, self.wcy = self.wx + self.ww / 2, self.wy - row_h * .3
        self.n_words = len(X)
        self._spr = {}
        # per-word photo colour + "ink" factor: used by the crisp word-lens around the cursor
        ts = cv2.resize(toned, (W // 8, H // 8), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        ss = cv2.resize(seg, (W // 8, H // 8), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        ix = np.clip(self.wcx // 8, 0, W // 8 - 1).astype(int)
        iy = np.clip(self.wcy // 8, 0, H // 8 - 1).astype(int)
        # Photo colour under each word (slightly brightened; hue-preserving soft clip on the next line)
        pc = ts[iy, ix] * 1.15
        self.wpc = pc / np.maximum(pc.max(-1, keepdims=True), 1.0)
        self.wsf = (.14 + .86 * ss[iy, ix]) * shade[np.clip(self.wcy, 0, H - 1).astype(int), 0]
        self.A = np.asarray(A)
        Mb = np.asarray(Mb)
        del A

        # ---- the portrait raster: the words in the TRUE COLOURS of the photo (chunked: small RAM)
        B = np.zeros((H, W, 3), np.uint8)
        step = 360
        for y0 in range(0, H, step):
            y1 = min(H, y0 + step)
            # Photo colour of this strip of rows (brightened a little)
            ph = toned[y0:y1].astype(np.float32) / 255 * 1.15
            ph = ph / np.maximum(ph.max(-1, keepdims=True), 1.0)                # hue-preserving soft clip
            # Text coverage: 1 where a letter is drawn, 0 elsewhere
            m = Mb[y0:y1].astype(np.float32)[..., None] / 255
            # Dim the background / dress using the person mask and the vertical shade
            sf = ((.14 + .86 * seg[y0:y1].astype(np.float32) / 255) * shade[y0:y1])[..., None]
            # Final pixel = photo colour x text coverage x mask  ->  the portrait written in words
            B[y0:y1] = np.clip(ph * m * sf, 0, 1) * 255
        self.B = B
        del toned, seg, Mb
        # ---- pyramids (area-filtered) for alias-free zooming
        # pA / pB = mip pyramids of the cloud (A) and the portrait (B). Every level is half the size of the previous one.
        self.pA, self.pB = [self.A], [self.B]
        while min(self.pA[-1].shape[:2]) // 2 >= 200:
            self.pA.append(cv2.resize(self.pA[-1], None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA))
            self.pB.append(cv2.resize(self.pB[-1], None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA))


    def sprite(self, li, size, wt):
        """one word rendered once at SPR x size; the lens scales it with sub-pixel accuracy (always crisp)"""
        key = (li, size, wt)
        hit = self._spr.get(key)
        if hit is None:
            L = self.langs[li]
            f = get_font(L["fonts"][wt], max(8, round(size * SPR)))
            # Tight bounding box of the word, measured from its baseline-left origin
            l, t, r, b = f.getbbox(L["text"], anchor="ls")
            # 2 px of padding so scaling never clips the anti-aliased edges
            pad = 2
            im = Image.new("L", (int(r - l) + 2 * pad, int(b - t) + 2 * pad), 0)
            ImageDraw.Draw(im).text((pad - l, pad - t), L["text"], font=f, fill=255, anchor="ls")
            hit = self._spr[key] = (np.asarray(im), l - pad, t - pad)
        return hit


def build_hero(mosaic, S=1900):
    """the huge glowing multi-script 'I love you' that opens (and closes) the video"""
    W, Hh = mosaic.W, mosaic.H
    by = {L["name"]: L for L in mosaic.langs}
    # Canvases for the three giant lines: premultiplied RGB + alpha
    rgb = np.zeros((S, S, 3), np.float32)
    alpha = np.zeros((S, S), np.float32)

    # Draw `text` centred. It can be split into parts; every part gets its own left -> right colour gradient.
    def put(text, lname, size, cy, parts):
        L = by.get(lname) or by["ENGLISH"]
        f = get_font((L if lname in by else by["ENGLISH"])["fonts"][1], size)
        total = f.getlength(text)
        x = (S - total) / 2
        for seg_text, c0, c1 in parts:
            seg_w = f.getlength(seg_text)
            m = Image.new("L", (S, S), 0)
            ImageDraw.Draw(m).text((x, cy), seg_text, font=f, fill=255, anchor="ls")
            m = np.asarray(m, np.float32) / 255
            cols = np.linspace(0, 1, S, dtype=np.float32)
            t = np.clip((cols - x / S) / max(seg_w / S, 1e-3), 0, 1)[None, :, None]
            grad = (np.array(c0, np.float32) * (1 - t) + np.array(c1, np.float32) * t) / 255
            np.maximum(rgb, grad * m[..., None], out=rgb)
            np.maximum(alpha, m, out=alpha)
            x += seg_w

    # Line 1: Gujarati (pink -> gold)
    put("પ્રેમ કરું", "GUJARATI", 250, S // 2 - 190, [("પ્રેમ કરું", (255, 170, 215), (255, 225, 150))])
    # Line 2: English - "I love" in gold, "you" in pink
    put("I love you", "ENGLISH", 300, S // 2 + 70,
        [("I love ", (255, 246, 205), (255, 205, 120)), ("you", (255, 150, 205), (255, 120, 190))])
    # Line 3: Telugu (lavender -> pink)
    put("నిన్ను ప్రేమిస్తున్నాను", "TELUGU", 215, S // 2 + 330, [("నిన్ను ప్రేమిస్తున్నాను", (200, 170, 255), (255, 175, 220))])
    # Pack as an RGBA image and return it together with its top-left position (centred on the mosaic)
    hero = np.dstack([rgb * 255, alpha * 255]).astype(np.uint8)
    return hero, (W / 2 - S / 2, Hh / 2 - S / 2)


# ----------------------------------------------------------------------------
# the renderer: stage + captions + code panel (builds every video frame)
# ----------------------------------------------------------------------------
class Renderer:
    """Turns time (seconds) into pictures.

    stage()      the 720x880 picture area: camera, cloud -> portrait, cursor lens, glow, bokeh
    overlay()    cursor, tooltip, captions and HUD text on top of the stage
    code_panel() the "typing" code window
    frame()      puts everything together into one 720x1280 video frame"""
    def __init__(self, mo, hero, duration):
        """mo = Mosaic, hero = giant "I love you" image, duration = video length in seconds.
        Defines the whole timeline: camera waypoints, cursor path, lens colours, captions and the typed code."""
        self.mo, self.hero_img, self.hero_off = mo, hero[0], hero[1]
        self.W, self.H = mo.W, mo.H
        # view width at which the WHOLE photo fits the stage: tall photos fit by height, wide photos by width
        self.s_full = max(mo.H * VW / VH, mo.W)
        self.T = REF_DURATION
        self.duration = duration
        # Pixel-coordinate grids of the stage (used for the lens / glow maths)
        yy, xx = np.mgrid[0:VH, 0:VW].astype(np.float32)
        self.XV, self.YV = xx, yy
        # Vignette: slightly darkens the corners of the stage
        r = np.hypot(xx - VW / 2, yy - VH / 2) / (VW * .86)
        self.vig = (1 - .55 * np.clip(r, 0, 1) ** 2.2)[..., None].astype(np.float32)
        # Feature positions (eye, lips, earring, hair) as fractions of the photo
        ft = dict(FEATURES)
        self.ft = ft
        # C = the centre of the photo
        C = (.5, .5)
        # Format of one waypoint:  (time in s,  centre as fraction of the photo,  zoom)
        # zoom 1.0 = the whole photo fits the stage, 0.32 = ~3.1x closer, 0.1667 = start / end (giant text)
        # camera waypoints: (time, centre in photo units, view width as a fraction of the mosaic)  -  ~3x zoom
        self.cam_wp = [
            (0.0, C, .1667), (4.8, C, 1.0), (6.0, C, .98),
            (8.4, ft["eye"], .32), (9.6, ft["eye"], .31),
            (10.8, ft["lips"], .31), (11.8, ft["lips"], .30),
            (12.8, ft["earring"], .31), (13.6, ft["earring"], .30),
            (14.6, ft["hair"], .32), (16.0, ft["hair"], .31),
            (18.3, C, 1.0), (19.4, C, .97), (22.0, C, .1667)]
        # Helper: nudge a point slightly, so the cursor is not exactly on the feature
        off = lambda p, du, dv: (p[0] + du, p[1] + dv)
        self.cur_keys = [                      # same timing as the camera moves -> the cursor travels WITH the view
            (5.8, (.80, .76)), (8.4, off(ft["eye"], .004, .006)), (9.6, off(ft["eye"], -.005, .004)),
            (10.8, off(ft["lips"], .004, .005)), (11.8, off(ft["lips"], -.005, .003)),
            (12.8, off(ft["earring"], .004, .004)), (13.6, off(ft["earring"], -.004, .005)),
            (14.6, off(ft["hair"], .004, .004)), (16.0, off(ft["hair"], -.006, .006)), (17.4, (.62, .82))]
        # Colour (hue in degrees) of the cursor lens over time: pink -> red -> orange -> gold
        self.hue_keys = [(6.5, (332,)), (9.5, (352,)), (12.0, (385,)), (13.8, (398,)), (16.0, (410,))]   # pink -> red -> orange -> gold
        # (start s, end s, label on the nav bar, status text) - drives the HUD in the top-right corner
        self.stages = [(0, 3.2, "HOME", "gathering"), (3.2, 6.2, "PORTRAIT", "portrait"), (6.2, 9.9, "EYE", "cursor ▸ colour · shine"),
                       (9.9, 12.0, "LIPS", "cursor ▸ colour · shine"), (12.0, 14.0, "EARRING", "cursor ▸ colour · shine"),
                       (14.0, 15.0, "HAIR", "cursor ▸ colour · shine"),
                       (15.0, 17.0, "BOKEH", "bokeh"), (17.0, 19.6, "PORTRAIT", "portrait"), (19.6, 99, "HOME", "looping")]
        # Labels of the navigation bar at the bottom of the stage
        self.nav = ["HOME", "PORTRAIT", "EYE", "LIPS", "EARRING", "HAIR", "BOKEH"]
        # The "N times" number in the captions = the real word count rounded to hundreds
        rounded = int(round(mo.n_words, -2)) or mo.n_words
        # (start s, end s, lines of text) - glowing serif captions on the stage
        self.captions = [
            (2.5, 4.7, ["every word, a different language…"]),
            (4.9, 6.5, ["…till the letter became you."]),
            (16.3, 18.2, ["every glow is “I love you”", "in another language."]),
            (18.4, 20.2, ["send this to the one", "you’d write it for ♥"])]
        # (start s, end s, text) - the code panel types each line between these two times
        self.code = [
            (-9, -8, '// i wrote "i love you" {:,} times. ♥'.format(rounded)),
            (0.05, 1.0, "const words = loveIn({}) // languages".format(len(mo.langs))),
            (1.3, 2.5, "camera.zoomOut(from: 'I love you')"),
            (3.0, 4.4, "words.become(myPhoto).inColour()"),
            (6.0, 7.4, "cursor.visit(eye, lips, earring, hair)"),
            (7.8, 8.9, "spot.colour().shine().float()"),
            (18.8, 20.3, "camera.zoomIn('I love you') // loop")]
        # Static caption under the stage
        self.pov = ["POV: I wrote “I love you” {:,} times…".format(rounded), "till the letter became you"]
        # Mip pyramid of the giant text so it stays smooth while it shrinks
        hp = [self.hero_img]
        while hp[-1].shape[0] // 2 >= 230:
            hp.append(cv2.resize(hp[-1], None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA))
        self.hpyr = hp
        # Tooltip state: (index of the word the tag is about, time it was chosen)
        self.tip = None
        self._fonts()
        self._static()

    # ---------------------------------------------------------------- fonts
    def _fonts(self):
        """Load the fonts used for the HUD, captions, tooltip and code window (with fallbacks)."""
        ug = "/usr/share/fonts/opentype/inter"
        self.f_cap = ui_font([f"{ug}/Inter-SemiBold.otf", "C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf",
                              "/System/Library/Fonts/Helvetica.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"], 26)
        mono = ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "C:/Windows/Fonts/consola.ttf",
                "/System/Library/Fonts/Menlo.ttc", "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf"]
        self.f_mono = ui_font(mono, 17)
        self.f_mono_s = ui_font(mono, 12)
        self.f_mono_xs = ui_font(mono, 11)
        self.f_tip = ui_font([f"{ug}/Inter-Medium.otf", "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf",
                              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"], 11)
        self.f_serif_i = ui_font([f"{_G}/cardo/Cardo-Italic.ttf", f"{_G}/crimsontext/CrimsonText-Italic.ttf",
                                  "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf",
                                  "C:/Windows/Fonts/georgiai.ttf", "C:/Windows/Fonts/timesi.ttf"], 34)
        self.f_heart = ui_font(["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/seguisym.ttf",
                                "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"], 26)

    # ---------------------------------------------------------------- static chrome
    def _static(self):
        # Dark vertical gradient as the page background
        """Draw everything that never changes ONCE: background, POV caption, empty code window, footer."""
        gy = np.linspace(0, 1, VID_H, dtype=np.float32)[:, None, None]
        col_col = np.array([7, 8, 15], np.float32) * (1 - gy) + np.array([4, 4, 9], np.float32) * gy
        bg = np.repeat(col_col, VID_W, axis=1)
        img = Image.fromarray(bg.astype(np.uint8))
        d = ImageDraw.Draw(img)
        # POV caption
        y = 890
        for li, line in enumerate(self.pov):
            # Each caption line is a list of (text, colour) parts so that "you" can be pink
            parts = [(line, (240, 240, 248))]
            if li == 1:
                parts = [("till the letter became ", (240, 240, 248)), ("you", (255, 140, 200)), (" ♥", (255, 255, 255))]
            tw = sum(self.f_cap.getlength(p[0]) if p[0] != " ♥" else self.f_heart.getlength(p[0]) for p in parts)
            x = (VID_W - tw) / 2
            for txt, c in parts:
                f = self.f_heart if txt == " ♥" else self.f_cap
                d.text((x, y + li * 36), txt, font=f, fill=c)
                x += f.getlength(txt)
        # code window
        self.cx0, self.cy0, self.cw, self.ch = 24, 968, 672, 262
        d.rounded_rectangle((self.cx0, self.cy0, self.cx0 + self.cw, self.cy0 + self.ch), 12, fill=(11, 15, 23), outline=(36, 42, 58))
        d.line((self.cx0, self.cy0 + 36, self.cx0 + self.cw, self.cy0 + 36), fill=(30, 36, 50))
        for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
            d.ellipse((self.cx0 + 16 + i * 20, self.cy0 + 13, self.cx0 + 26 + i * 20, self.cy0 + 23), fill=c)
        d.text((self.cx0 + self.cw - 16, self.cy0 + 11), "love-letter.py", font=self.f_mono_xs, fill=(110, 118, 140), anchor="ra")
        d.line((self.cx0, self.cy0 + self.ch - 30, self.cx0 + self.cw, self.cy0 + self.ch - 30), fill=(30, 36, 50))
        d.ellipse((self.cx0 + 16, self.cy0 + self.ch - 19, self.cx0 + 22, self.cy0 + self.ch - 13), fill=(80, 230, 140))
        d.text((self.cx0 + 30, self.cy0 + self.ch - 22), "live   python · opencv · pillow", font=self.f_mono_xs, fill=(120, 128, 150))
        d.text((self.cx0 + self.cw - 16, self.cy0 + self.ch - 22), "colour mode", font=self.f_mono_xs, fill=(120, 128, 150), anchor="ra")
        # footer
        txt = "I LOVE YOU IN {}+ LANGUAGES  ·  MADE WITH CODE".format(max(10, len(self.mo.langs) // 10 * 10))
        d.ellipse((VID_W / 2 - 215, 1254, VID_W / 2 - 209, 1260), fill=(255, 120, 180))
        d.text((VID_W / 2 - 198, 1249), txt, font=self.f_mono_xs, fill=(150, 156, 176))
        self.static = np.asarray(img)

    # ---------------------------------------------------------------- stage
    @staticmethod
    def _ease(x):                                    # smoothstep: zero speed at both ends
        x = min(max(x, 0.0), 1.0)
        return x * x * (3 - 2 * x)

    def _cam(self, t):
        """glide between waypoints. The zoom target stays anchored on screen while zooming, so pan and zoom
        form ONE smooth motion (no sideways swooping)."""
        wp = self.cam_wp
        dims = np.array([self.W, self.H], float)
        sf = self.s_full
        if t <= wp[0][0]:
            c, s = np.array(wp[0][1], float) * dims, max(wp[0][2] * sf, 540.0)
        elif t >= wp[-1][0]:
            c, s = np.array(wp[-1][1], float) * dims, max(wp[-1][2] * sf, 540.0)
        else:
            # Find the segment (waypoint i -> i+1) that contains time t
            i = next(i for i in range(len(wp) - 1) if t <= wp[i + 1][0])
            (ta, ca, za), (tb, cb, zb) = wp[i], wp[i + 1]
            # e = eased progress 0..1 inside this segment
            e = self._ease((t - ta) / (tb - ta))
            # Waypoint centres converted from photo fractions to mosaic pixels
            c0, c1 = np.array(ca, float) * dims, np.array(cb, float) * dims
            s0, s1 = max(za * sf, 540.0), max(zb * sf, 540.0)
            # Zoom is interpolated in LOG space, so it feels like a constant-speed zoom
            s = math.exp(math.log(s0) + (math.log(s1) - math.log(s0)) * e)
            if s1 <= s0:                              # zooming IN: the destination stays anchored
                c = c1 - (c1 - c0) / s0 * (1 - e) * s
            else:                                     # zooming OUT: the thing we leave stays anchored
                c = c0 - (c0 - c1) / s1 * e * s
        # Never zoom in further than a 540 px wide view (keeps text sharp)
        s = max(s, 540.0)
        c = c + np.array([.0025 * s * math.sin(t * .8), .002 * s * math.cos(t * .65)])   # slow breathing
        return float(c[0]), float(c[1]), float(s)

    def _sample(self, pyr, ox, oy, cx, cy, s):
        """alias-free zoom: blend the two mip levels around the exact scale (trilinear)"""
        k = VW / s
        sh = s * VH / VW
        # x = which mip level fits the current zoom (a fractional number, e.g. 1.4 = between level 1 and 2)
        x = max(0.0, math.log2(1.0 / k))
        # Blend the two neighbouring levels (trilinear filtering) - this removes shimmering while zooming
        l0 = min(int(x), len(pyr) - 1)
        l1 = min(l0 + 1, len(pyr) - 1)
        w = (x - l0) if l1 > l0 else 0.0

        # Scale + translate pyramid level `l` into the stage-sized view with one affine warp
        def warp(l):
            sc = 2 ** l
            kL = k * sc
            M = np.float32([[kL, 0, -kL * (cx - s / 2 - ox) / sc], [0, kL, -kL * (cy - sh / 2 - oy) / sc]])
            return cv2.warpAffine(pyr[l], M, (VW, VH), flags=cv2.INTER_CUBIC if kL > 1.05 else cv2.INTER_LINEAR,
                                  borderMode=cv2.BORDER_CONSTANT).astype(np.float32)
        out = warp(l0)
        if w > .01:
            out = out * (1 - w) + warp(l1) * w
        return out / 255

    def lens_words(self, cwx, cwy, cx, cy, s, k, e, R, hue):
        """the cursor lens, done at WORD level: every word near the cursor grows and drifts outward smoothly,
        stays perfectly crisp and upright, and takes on a glowing colour."""
        mo = self.mo
        x0w, y0w = cx - s / 2, cy - s * VH / VW / 2
        Rw = R / k                                                   # lens radius in mosaic px
        canvas = np.zeros((VH, VW, 3), np.float32)
        # Only the words close enough to the cursor matter
        sel = np.nonzero((np.abs(mo.wcx - cwx) < Rw + 90) & (np.abs(mo.wcy - cwy) < Rw + 60))[0]
        # Distance of every stage pixel from the cursor
        r2 = np.sqrt((self.XV - (cwx - x0w) * k) ** 2 + (self.YV - (cwy - y0w) * k) ** 2)
        # `cover` (0..1) marks where the ordinary small words are dimmed, because bigger words replace them
        cover = smooth(np.clip((1 - r2 / R) * 2.2, 0, 1))[..., None].astype(np.float32)
        if len(sel) == 0:
            return canvas, cover
        # Fmax = growth factor of a word right under the cursor (grows with the lens strength e)
        Fmax = 1 + 1.25 * e
        # Offset of every word from the cursor, and its distance
        dxw, dyw = mo.wcx[sel] - cwx, mo.wcy[sel] - cwy
        dd = np.hypot(dxw, dyw)
        # prof: 1 at the cursor -> 0 at the rim of the lens (smooth bump, so there is no visible edge)
        prof = smooth(np.clip(1 - dd / Rw, 0, 1)).astype(np.float32)
        g = 1 + (Fmax - 1) * prof                                    # grow factor (also pushes words outward)
        # New word centres: pushed outward by the same factor they grow by, so the words do not overlap
        ncx, ncy = cwx + dxw * g, cwy + dyw * g
        # Lens colour for this moment
        hc = hsv2rgb(hue, .70, 1.0)
        # Normal word colour = the photo colour under the word
        pc = mo.wpc[sel] * mo.wsf[sel, None] * 1.25
        lum = pc.mean(-1, keepdims=True)
        tint = (prof * e)[:, None]
        # Near the cursor blend toward the lens colour and add brightness ("shine")
        col = pc * (1 - .60 * tint) + lum * hc * 2.4 * .60 * tint + hc * (.30 * tint)
        col = col * (1 + .45 * tint)
        # Keep colours inside 0..1 without changing their hue
        col = col / np.maximum(col.max(-1, keepdims=True), 1.0)
        # Draw the biggest (closest) words last so they sit on top
        order = np.argsort(prof)                                     # biggest words drawn last
        for j in order:
            i = sel[j]
            spr, ox, oy = mo.sprite(int(mo.wli[i]), int(mo.wsz[i]), int(mo.wwt[i]))
            h, w = spr.shape
            # Scale from the stored sprite to the screen = zoom x lens growth / sprite scale
            rs = k * float(g[j]) / SPR
            # Word origin (left, baseline) after the lens moved and scaled it
            orx = ncx[j] - mo.ww[i] / 2 * g[j]                       # word origin (left baseline) after the lens
            ory = ncy[j] + mo.row_h * .3 * g[j]
            # Top-left corner of the sprite on screen
            tlx = (orx - x0w) * k + ox * rs
            tly = (ory - y0w) * k + oy * rs
            X0, Y0 = max(int(math.floor(tlx)), 0), max(int(math.floor(tly)), 0)
            X1, Y1 = min(int(math.ceil(tlx + w * rs)) + 1, VW), min(int(math.ceil(tly + h * rs)) + 1, VH)
            if X1 <= X0 or Y1 <= Y0:
                continue
            # Affine matrix with a SUB-PIXEL offset -> words glide smoothly, never jump pixel by pixel
            M = np.float32([[rs, 0, tlx - X0], [0, rs, tly - Y0]])
            m = cv2.warpAffine(spr, M, (X1 - X0, Y1 - Y0), flags=cv2.INTER_LINEAR)
            a_w = float(smooth(min(1.0, float(prof[j]) * 3.0)))      # fades in from the rim: no popping
            roi = canvas[Y0:Y1, X0:X1]
            np.maximum(roi, m[..., None] * (col[j] * (a_w / 255.0)), out=roi)
        return canvas, cover

    @staticmethod
    def _expose(img, ex):
        """exposure with a hue-preserving soft clip"""
        img = img * ex
        return img / np.maximum(img.max(-1, keepdims=True), 1.0)

    def stage(self, t):
        """Render the 720x880 stage for time t (seconds on the 22 s timeline).
        Returns (8-bit image, info) where `info` carries the camera / cursor values the overlay needs."""
        mo, W, H = self.mo, self.W, self.H
        # 1) CAMERA: centre (cx, cy) and view width s in mosaic pixels;  k = screen pixels per mosaic pixel
        cx, cy, s = self._cam(t)
        k = VW / s
        sh = s * VH / VW
        # ---- the portrait is already inside the words; the colours simply settle to the photo as the camera
        #      pulls back (driven by the zoom scale itself, never by a time-based wave)
        # 2) CLOUD -> PORTRAIT:  pk depends ONLY on the zoom k (0 = zoomed in, 1 = zoomed out)
        pk = float(smooth((.42 - k) / .22))
        # mt: 0 = pastel cloud colours, 1 = true photo colours. Held at 1 for the whole middle part of the video.
        mt = pk if (t < 4.8 or t > 19.4) else 1.0
        # The cloud fades in at the very start and fades out again at the end of the loop
        gain = min(.30 + .70 * float(smooth(t / 2.2)), 1 - .75 * float(smooth((t - 19.8) / 2.2)))
        # Exposure: thin text looks dark when small, so brighten more when zoomed out (hue is preserved)
        ex = 3.9 - 1.3 * float(smooth((k - .17) / .4))        # thin text averages dark when small -> expose it up
        # Sample the cloud (a) and the portrait (b) at the current camera position
        a = self._expose(self._sample(mo.pA, 0, 0, cx, cy, s), 2.1)
        b = self._expose(self._sample(mo.pB, 0, 0, cx, cy, s), ex)
        # Mix them: this is the picture before the effects below are added
        base = a * gain * (1 - mt) + b * mt
        # ---- giant hero text
        # The giant text is only visible at the start and at the end of the loop
        gate = float(np.clip(1 - smooth((t - 2.2) / 2.6) + smooth((t - 19.2) / 2.2), 0, 1))   # only at the start / end of the loop
        h_alpha = float(np.clip((k - .3) / .5, 0, 1)) * gate
        if h_alpha > 0.01:
            hr = self._sample(self.hpyr, self.hero_off[0], self.hero_off[1], cx, cy, s)
            ha = hr[..., 3:4] * h_alpha
            base = base * (1 - .9 * ha) + hr[..., :3] * h_alpha * 1.05
        # ---- cursor: a smooth magnifying lens - the words under it grow, take colour and shine
        # 3) CURSOR: position along the keyframes + a tiny drifting motion so it feels alive
        cu = interp_keys(self.cur_keys, t)
        cwx = cu[0] * W + 5 * math.sin(t * .9)
        cwy = cu[1] * H + 4 * math.cos(t * .75)
        # Cursor position on the screen (mosaic coordinates -> stage pixels)
        cvx, cvy = (cwx - (cx - s / 2)) * k, (cwy - (cy - sh / 2)) * k
        # Cursor opacity: fades in / out, and also fades if it ever leaves the stage
        c_alpha = fade(t, 5.9, 17.4, .5) * float(np.clip(1 + min(cvx, VW - cvx, cvy, VH - cvy) / 40.0, 0, 1))
        # sp = strength of the lens / spotlight (0 = off, 1 = full)
        sp = fade(t, 6.8, 16.8, .9)
        # Lens colour at this moment
        hue = float(interp_keys(self.hue_keys, t)[0])
        if sp > .005:
            e = float(self._ease(sp))
            R = 170.0 * (.55 + .45 * e)                          # lens radius (view px)
            canvas, cover = self.lens_words(cwx, cwy, cx, cy, s, k, e, R, hue)
            base = base * (1 - .62 * cover * e) * 1.0 + canvas   # words under the cursor are replaced by bigger, glowing ones
            r = np.sqrt((self.XV - cvx) ** 2 + (self.YV - cvy) ** 2)
            col = hsv2rgb(hue, .70, 1.0)
            gt = np.exp(-(r / (R * .85)) ** 2 * 1.5).astype(np.float32)[..., None]
            g2 = np.exp(-(r / (R * 1.6)) ** 2 * 1.6).astype(np.float32)[..., None]
            base = base * (1 + .25 * gt * e) + col * (g2 * g2 * .15 * e)                 # soft shine + halo
        # ---- bokeh / defocus
        bk = float(smooth((t - 15.0) / .9) * (1 - smooth((t - 16.1) / 1.0)))
        if bk > .02:
            rad = int(5 + 10 * bk)
            ker = np.zeros((2 * rad + 1, 2 * rad + 1), np.float32)
            cv2.circle(ker, (rad, rad), rad, 1.0, -1)
            ker /= ker.sum()
            lit = np.minimum(base, 1.0) * 1.15                                # light the words, then defocus them
            bok = cv2.filter2D(np.clip(lit - .30, 0, None), -1, ker) * 2.4
            tint = hsv2rgb(hue + 40, .6, 1.0)
            bok = np.minimum(bok * (.55 + .45 * tint), 1.1)                   # warm / colourful discs, never blown out
            soft = cv2.GaussianBlur(lit, (0, 0), 3 + 6 * bk)
            base = base * (1 - bk) + (soft * .5 + bok) * bk
        # ---- bloom + vignette
        # Bloom: blur the bright parts and add them back - this creates the soft glow
        bl_strength = .22 + .8 * h_alpha + .35 * sp
        small = cv2.resize(np.clip(base - .45, 0, None), (VW // 2, VH // 2), interpolation=cv2.INTER_AREA)
        bloom = cv2.GaussianBlur(small, (0, 0), 7) + cv2.GaussianBlur(small, (0, 0), 18) * .8
        bloom = cv2.resize(bloom, (VW, VH), interpolation=cv2.INTER_LINEAR)
        base = (base + bloom * bl_strength) * self.vig
        # Convert to 8-bit. A tiny random noise (dither) is added so smooth gradients never show colour bands
        img = (np.clip(base, 0, 1) * 255 + np.random.default_rng(int(t * 1000)).random((VH, VW, 1), np.float32)).astype(np.uint8)
        # Values that overlay() needs (cursor position, zoom, lens strength ...)
        info = dict(cx=cx, cy=cy, s=s, k=k, cvx=cvx, cvy=cvy, cwx=cwx, cwy=cwy, c_alpha=c_alpha, sp=sp, hue=hue)
        return img, info

    # ---------------------------------------------------------------- overlays on the stage
    def overlay(self, img, t, info):
        """Draw the 2-D extras on top of the stage: progress bar, cursor, language tooltip, captions, HUD text."""
        mo = self.mo
        # progress bar
        pw = int(VW * t / self.T)
        if pw > 0:
            grad = np.linspace([255, 120, 180], [255, 214, 120], max(pw, 2))[:pw].astype(np.uint8)
            img[VH - 14:VH - 11, :pw] = grad[None]
        # cursor ring + dot
        if info["c_alpha"] > .02:
            x, y = int(info["cvx"]), int(info["cvy"])
            pulse = 14 + 6 * math.sin(t * 5)
            ring = img.copy()
            cv2.circle(ring, (x, y), int(pulse), (255, 150, 205), 2, cv2.LINE_AA)
            cv2.circle(ring, (x, y), 4, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.addWeighted(ring, info["c_alpha"], img, 1 - info["c_alpha"], 0, img)
        # Switch to Pillow for anti-aliased text and rounded shapes
        pil = Image.fromarray(img).convert("RGBA")
        # A transparent layer that everything below is drawn on; merged with the stage at the very end
        ov = Image.new("RGBA", pil.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        # captions
        for (a, b, lines) in self.captions:
            al = fade(t, a, b, .4)
            if al > .01:
                n = len(lines)
                y0 = 54 if n == 1 else 38
                for i, line in enumerate(lines):
                    self._glow_text(ov, line, (VW / 2, y0 + i * 40), al)
        # cursor arrow + tooltip
        if info["c_alpha"] > .02:
            x, y = info["cvx"], info["cvy"]
            pts = [(x, y), (x, y + 19), (x + 5, y + 14.5), (x + 9, y + 23), (x + 12, y + 21.5), (x + 8, y + 13), (x + 14.5, y + 13)]
            d.polygon(pts, fill=(255, 255, 255, int(255 * info["c_alpha"])), outline=(20, 10, 30, int(255 * info["c_alpha"])))
            if info["sp"] > .5:
                L = mo.langs[self._tip_lang(t, info["cwx"], info["cwy"])]
                f_l = get_font(L["font"], 12)
                head = L["name"] + "  -  "
                w1, w2 = self.f_tip.getlength(head), f_l.getlength(L["text"])
                bw = w1 + w2 + 16
                tx = min(max(x + 14, 8), VW - bw - 8)
                ty = min(y + 24, VH - 50)
                al = int(240 * min(1, (info["sp"] - .5) * 3) * info["c_alpha"])
                d.rounded_rectangle((tx, ty, tx + bw, ty + 22), 5, fill=(22, 14, 28, al), outline=(255, 120, 185, int(al * .8)))
                d.text((tx + 8, ty + 11), head, font=self.f_tip, fill=(255, 255, 255, al), anchor="lm")
                d.text((tx + 8 + w1, ty + 11), L["text"], font=f_l, fill=(255, 255, 255, al), anchor="lm")
        if not (info["c_alpha"] > .02 and info["sp"] > .5):
            self.tip = None
        # HUD
        # Draw text with a 1 px dark shadow so it stays readable on any background
        sh = lambda xy, tx, f, c, **kw: (d.text((xy[0] + 1, xy[1] + 1), tx, font=f, fill=(0, 0, 0, 200), **kw),
                                         d.text(xy, tx, font=f, fill=c, **kw))
        # The word counter counts up while the cloud forms, then stays at the real number
        n = int(max(38, mo.n_words * float(smooth((t - .4) / 4.4)))) if t < 12 else mo.n_words
        sh((14, 12), "LOVE_LETTER.py", self.f_mono_s, (255, 255, 255, 215))
        sh((14, 28), "words {:,} · langs {}".format(n, len(mo.langs)), self.f_mono_xs, (200, 205, 220, 190))
        sh((VW - 14, 12), "{:02d}:{:02d}".format(int(t), int((t % 1) * 30)), self.f_mono_s, (255, 255, 255, 215), anchor="ra")
        # Which stage of the video are we in? (from the table in __init__)
        stage = next((s for s in self.stages if s[0] <= t < s[1]), self.stages[-1])
        sh((VW - 14, 28), "● {}".format(stage[3].upper() if stage[3].startswith("cursor") else stage[3]), self.f_mono_xs, (255, 170, 215, 215), anchor="ra")
        sh((VW - 14, 43), "zoom {:.1f}×".format(self.s_full / info["s"]), self.f_mono_xs, (200, 205, 220, 190), anchor="ra")
        for i, name in enumerate(self.nav):
            x = 18 + i * 97
            act = name == stage[2]
            sh((x, VH - 32), name, self.f_mono_xs, (255, 255, 255, 235) if act else (190, 195, 210, 110))
        pil.alpha_composite(ov)
        return np.asarray(pil.convert("RGB"))

    def _tip_lang(self, t, wx, wy):
        """language of the word under the cursor - changes only after a short dwell (no flicker)"""
        mo = self.mo
        d = (mo.wcx - wx) ** 2 + (mo.wcy - wy) ** 2
        # The word nearest to the cursor
        cand = int(np.argmin(d))
        # Keep showing the same word's language. Only switch after 0.8 s AND if the new word is clearly closer -
        # this stops the tooltip from flickering between languages.
        if self.tip is None or t < self.tip[1]:
            self.tip = (cand, t)
        elif cand != self.tip[0] and t - self.tip[1] > .8 and d[cand] < .5 * d[self.tip[0]]:
            self.tip = (cand, t)
        return int(mo.wli[self.tip[0]])

    def _glow_text(self, ov, text, center, alpha):
        """soft glowing serif-italic caption (hearts via a symbol font)"""
        # Split out the heart symbol - it needs a symbol font
        parts = re.split("(♥)", text)
        widths = [(self.f_heart if p == "♥" else self.f_serif_i).getlength(p) for p in parts]
        x = center[0] - sum(widths) / 2
        # Draw a pink copy, blur it (glow), then draw the sharp white text on top
        glow = Image.new("RGBA", ov.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        d = ImageDraw.Draw(ov)
        for p, w in zip(parts, widths):
            f = self.f_heart if p == "♥" else self.f_serif_i
            gd.text((x, center[1]), p, font=f, fill=(255, 150, 210, int(255 * alpha)), anchor="lm")
            d.text((x + 1, center[1] + 1), p, font=f, fill=(0, 0, 0, int(150 * alpha)), anchor="lm")
            d.text((x, center[1]), p, font=f, fill=(255, 255, 255, int(255 * alpha)), anchor="lm")
            x += w
        from PIL import ImageFilter
        ov.alpha_composite(glow.filter(ImageFilter.GaussianBlur(7)))

    # ---------------------------------------------------------------- code panel (typed live)
    # Tiny tokenizer for syntax colours:  comment | string | const | function name | number | any other character
    TOK = re.compile(r"(//.*$)|(\"[^\"]*\"|'[^']*')|(\bconst\b)|(\b[A-Za-z_]\w*(?=\())|(\d+)|(.)")

    def code_panel(self, canvas, t):
        # Cut out the inside of the code window - we draw onto this crop and paste it back at the end
        """Draw the code window: each line is "typed" between its start and end time, the newest line is highlighted."""
        panel = Image.fromarray(canvas[self.cy0 + 37:self.cy0 + self.ch - 31, self.cx0 + 1:self.cx0 + self.cw - 1])
        d = ImageDraw.Draw(panel, "RGBA")
        fm = self.f_mono
        # Index of the line being typed right now (it gets the pink highlight bar)
        last = max((i for i, (a, b, _) in enumerate(self.code) if t >= a), default=0)
        cw = fm.getlength("M")
        for i, (a, b, text) in enumerate(self.code):
            if t < a:
                break
            # How many characters of this line are visible: grows linearly between start and end time
            n = len(text) if t >= b else int(len(text) * (t - a) / (b - a))
            y = 6 + i * 26
            if i == last:
                d.rectangle((0, y - 3, panel.width, y + 22), fill=(255, 110, 170, 30))
                d.rectangle((0, y - 3, 3, y + 22), fill=(255, 110, 170, 230))
            d.text((16, y + 2), str(i + 1), font=self.f_mono_s, fill=(70, 78, 98))
            x = 56
            # Syntax highlighting: choose a colour per token type
            for m in self.TOK.finditer(text[:n]):
                s = m.group(0)
                c = (205, 214, 230)
                if m.group(1): c = (98, 110, 135)
                elif m.group(2): c = (255, 200, 125)
                elif m.group(3): c = (195, 145, 255)
                elif m.group(4): c = (125, 195, 255)
                elif m.group(5): c = (255, 165, 125)
                for ch in s:
                    if ch == "♥":
                        d.text((x, y + 1), ch, font=fm, fill=(255, 255, 255))
                    else:
                        d.text((x, y + 2), ch, font=fm, fill=c)
                    x += cw
            # Blinking text cursor (toggles twice per second)
            if i == last and int(t * 2) % 2 == 0:
                d.rectangle((x + 1, y + 3, x + 3, y + 22), fill=(255, 140, 190))
        canvas[self.cy0 + 37:self.cy0 + self.ch - 31, self.cx0 + 1:self.cx0 + self.cw - 1] = np.asarray(panel.convert("RGB"))

    # ---------------------------------------------------------------- one full video frame
    def frame(self, t_real):
        # Convert real time to the 22 s reference timeline (so --duration just speeds things up / slows down)
        """Complete 720x1280 RGB frame for t_real seconds of the real video (stage + overlay + captions + code)."""
        t = t_real * self.T / self.duration
        img, info = self.stage(t)
        img = self.overlay(img, t, info)
        canvas = self.static.copy()
        # Paste the stage into the top of the static page (background, caption, code window, footer)
        canvas[:VH, :VW] = img
        self.code_panel(canvas, t)
        return canvas


# ----------------------------------------------------------------------------
# video output
# ----------------------------------------------------------------------------
def open_writer(path, fps, audio=None):
    # Find ffmpeg: on PATH first, then the copy bundled with the imageio-ffmpeg package (if installed)
    """Start the video encoder. Returns two functions: write(frame) and close()."""
    exe = shutil.which("ffmpeg")
    if exe is None:
        try:
            import imageio_ffmpeg
            exe = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            exe = None
    if exe:
        # Raw RGB frames are piped into ffmpeg and encoded as H.264 (yuv420p = plays on every phone / browser)
        cmd = [exe, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{VID_W}x{VID_H}",
               "-r", str(fps), "-i", "-"]
        # Optional soundtrack: video from input 0, audio from input 1, stop at the shorter one
        if audio:
            cmd += ["-i", audio, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k", "-shortest"]
        cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        return lambda fr: p.stdin.write(fr.tobytes()), lambda: (p.stdin.close(), p.wait())
    # No ffmpeg anywhere: fall back to OpenCV's writer (works, but bigger file and no audio)
    print("ffmpeg not found - falling back to OpenCV mp4v (no audio, larger file)")
    vw = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (VID_W, VID_H))
    return (lambda fr: vw.write(cv2.cvtColor(fr, cv2.COLOR_RGB2BGR))), vw.release


def main():
    # Command-line options (run with --help to see them all)
    """Command-line entry point:  read options -> build mosaic -> build giant text -> render every frame -> save the MP4."""
    ap = argparse.ArgumentParser(description="colourful 'I love you' word-mosaic portrait video")
    ap.add_argument("--photo", required=True)
    ap.add_argument("--out", default="love_letter.mp4")
    ap.add_argument("--world", type=int, default=5400, help="mosaic height in px (width follows the photo)")
    ap.add_argument("--row", type=int, default=22, help="text row height in mosaic px")
    ap.add_argument("--fps", type=int, default=FPS)
    ap.add_argument("--duration", type=float, default=REF_DURATION)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--no-seg", action="store_true", help="skip background removal")
    ap.add_argument("--still", help="also save the mosaic portrait as an image")
    ap.add_argument("--audio", help="optional audio file to add")
    ap.add_argument("--frames", type=int, help="render only the first N frames")
    ap.add_argument("--snap", help="comma separated times (s): save those frames as PNG and exit")
    for k in FEATURES:
        ap.add_argument(f"--{k}", help=f"{k} position as fractions of the photo, 'x,y' (e.g. 0.28,0.29)")
    # Options given by the user (--eye / --lips / --earring / --hair) replace the default camera stops
    a = ap.parse_args()
    for k in FEATURES:
        v = getattr(a, k)
        if v:
            FEATURES[k] = tuple(float(c) for c in v.split(","))
    if not features.check("raqm"):
        print("WARNING: Pillow was built without libraqm - Indic/Arabic text will be shaped badly "
              "(pip install -U pillow usually fixes it).")

    # Pipeline:  1) word mosaic   2) giant text   3) render all frames   4) save the video
    t0 = time.time()
    print("1/4 building the word mosaic ...")
    mo = Mosaic(a.photo, a.world, a.row, a.seed, not a.no_seg)
    print(f"    {mo.n_words:,} words, {len(mo.langs)} languages  ({time.time() - t0:.0f}s)")
    # Optional: save the portrait (photo colours) as a picture
    if a.still:
        cv2.imwrite(a.still, cv2.cvtColor(cv2.resize(mo.B, (int(mo.W * 2160 / mo.H), 2160), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2BGR))
        print("    saved", a.still)
    print("2/4 hero text ...")
    hero = build_hero(mo)
    r = Renderer(mo, hero, a.duration)
    n = int(round(a.duration * a.fps))
    if a.frames:
        n = min(n, a.frames)
    # Debug helper: render single frames as PNG files and stop - handy for checking one moment quickly
    if a.snap:
        for tt in a.snap.split(","):
            cv2.imwrite(f"snap_{float(tt):05.2f}.png", cv2.cvtColor(r.frame(float(tt) * a.duration / REF_DURATION), cv2.COLOR_RGB2BGR))
        return
    print(f"3/4 rendering {n} frames ...")
    write, close = open_writer(a.out, a.fps, a.audio)
    # Main loop: render frame i  ->  send it to the encoder
    for i in range(n):
        write(r.frame(i / a.fps))
        if i % 60 == 0:
            print(f"    frame {i}/{n}  ({time.time() - t0:.0f}s)")
    close()
    print(f"4/4 done -> {a.out}   ({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
