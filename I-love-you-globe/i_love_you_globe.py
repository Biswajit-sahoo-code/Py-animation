#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
i_love_you_globe.py  -  recreates the "pov: i wrote 'I love you' 22,000 times...
and it became the world" animation as an MP4 (720x1280, 30 fps).

What it draws (same beats as the original video)
  0. LAND    dots and words drift in from space and collect into a dotted pink globe; the 'sentences' and 'languages' counters
             climb while languages.json types itself out in the code panel.
  1. WORDS   the camera dives toward the surface, dots dissolve into words.
  2. FLY-IN  the camera tilts and glides country to country.  Every country is
             covered ONLY with "I love you" in that country's most spoken
             languages, in their own scripts (India -> Hindi, Bengali, Telugu,
             Marathi, Tamil, Gujarati, Urdu, Kannada ...).  Word frequency
             follows each language's share of speakers.
  3. QUOTE   pull back to the Asia-facing globe, closing quote + button.

Install
    pip install numpy pillow shapely
    ffmpeg must be on PATH   (https://ffmpeg.org  /  apt install ffmpeg  /  brew install ffmpeg)
Fonts (Noto) and country borders (Natural Earth) are downloaded automatically
on the first run into ./fonts and ./data  (needs internet once).

Usage
    python i_love_you_globe.py                         # default tour -> i_love_you_globe.mp4
    python i_love_you_globe.py --countries USA BRA FRA DEU NGA IND CHN JPN
    python i_love_you_globe.py --countries IND         # zoom into one country only
    python i_love_you_globe.py --list                  # country codes available
    python i_love_you_globe.py --stills 3 9 14 --out preview   # quick PNG previews
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, features
from shapely import contains_xy
from shapely.geometry import shape

# --------------------------------------------------------------------------- #
#  Layout / style constants
# --------------------------------------------------------------------------- #
W, H = 720, 1280
VX0, VY0, VW, VH = 0, 0, 720, 853         # 3D viewport = top 2/3 of the video
CODE_TOP = 853                            # bottom 1/3 (y 853..1280) = VS Code window
VCX, VCY = VW / 2, VH / 2 - 6             # projection centre inside viewport
FOCAL = 1010.0                            # px; globe radius ~310 px at far zoom
FAR_DIST, NEAR_DIST, NEAR_TILT = 3.4, 0.34, 52.0
HW = 0.0075                               # text em-height in radians of arc (~48 km)

BG, VBG = (5, 4, 9), (8, 5, 13)
PINK = (255, 92, 160)
DOT_OTHER, DOT_TARGET = (196, 74, 138), (255, 126, 188)
GRAY, DIM = (140, 130, 152), (92, 84, 104)

SENT_TOTAL, LANG_TOTAL = 23733, 189       # numbers shown in the original video
MODES = ["land", "words", "fly-in", "quote"]

ROOT = Path(__file__).resolve().parent
FONT_DIR, DATA_DIR = ROOT / "fonts", ROOT / "data"
GEOJSON_URL = ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
               "master/geojson/ne_110m_admin_0_countries.geojson")

# --------------------------------------------------------------------------- #
#  Fonts  (Noto, auto-downloaded lazily - only the scripts you actually use)
# --------------------------------------------------------------------------- #
_NOTO = "https://raw.githubusercontent.com/notofonts/notofonts.github.io/main/fonts"
_CJK = "https://raw.githubusercontent.com/notofonts/noto-cjk/main/Sans/SubsetOTF"


def _noto(folder, name):
    return (f"{name}.ttf", f"{_NOTO}/{folder}/hinted/ttf/{name}.ttf")


FONT_FILES = {
    "latin": _noto("NotoSans", "NotoSans-Bold"),          # Latin + Cyrillic + Greek
    "regular": _noto("NotoSans", "NotoSans-Regular"),
    "mono": _noto("NotoSansMono", "NotoSansMono-Regular"),
    "serif_i": _noto("NotoSerif", "NotoSerif-Italic"),
    "arab": _noto("NotoSansArabic", "NotoSansArabic-Bold"),   # Arabic, Urdu, Uyghur
    "deva": _noto("NotoSansDevanagari", "NotoSansDevanagari-Bold"),  # Hindi, Marathi
    "beng": _noto("NotoSansBengali", "NotoSansBengali-Bold"),
    "telu": _noto("NotoSansTelugu", "NotoSansTelugu-Bold"),
    "taml": _noto("NotoSansTamil", "NotoSansTamil-Bold"),
    "knda": _noto("NotoSansKannada", "NotoSansKannada-Bold"),
    "gujr": _noto("NotoSansGujarati", "NotoSansGujarati-Bold"),
    "mlym": _noto("NotoSansMalayalam", "NotoSansMalayalam-Bold"),
    "guru": _noto("NotoSansGurmukhi", "NotoSansGurmukhi-Bold"),
    "sc": ("NotoSansSC-Bold.otf", f"{_CJK}/SC/NotoSansSC-Bold.otf"),
    "jp": ("NotoSansJP-Bold.otf", f"{_CJK}/JP/NotoSansJP-Bold.otf"),
    "kr": ("NotoSansKR-Bold.otf", f"{_CJK}/KR/NotoSansKR-Bold.otf"),
}
_font_cache: dict = {}


def font(key: str, size: int):
    k = (key, size)
    if k in _font_cache:
        return _font_cache[k]
    fname, url = FONT_FILES[key]
    path = FONT_DIR / fname
    if not path.exists():
        try:
            FONT_DIR.mkdir(exist_ok=True)
            print(f"  downloading font {fname} ...", flush=True)
            urllib.request.urlretrieve(url, path)
        except Exception as exc:  # offline -> fall back to Latin font
            print(f"  ! could not download {fname}: {exc}")
    try:
        f = ImageFont.truetype(str(path), size)
    except Exception:
        f = font("latin", size) if key != "latin" else ImageFont.load_default()
    _font_cache[k] = f
    return f


# --------------------------------------------------------------------------- #
#  Countries: centre, radius of coverage (deg), horizontal label pitch (km) and
#  "I love you" in the country's MOST SPOKEN languages
#  (language, phrase, font-key, share-of-speakers weight)
# --------------------------------------------------------------------------- #
COUNTRIES = {
    "USA": dict(name="United States", center=(39.0, -98.0), R=30, dx=260, langs=[
        ("English", "I love you", "latin", 58), ("Spanish", "Te amo", "latin", 18),
        ("Chinese", "我爱你", "sc", 5), ("Tagalog", "Mahal kita", "latin", 3),
        ("Vietnamese", "Anh yêu em", "latin", 3), ("Arabic", "أحبك", "arab", 2),
        ("Korean", "사랑해", "kr", 2), ("French", "Je t'aime", "latin", 2)]),
    "MEX": dict(name="Mexico", center=(23.5, -102.0), R=15, dx=260, langs=[
        ("Spanish", "Te amo", "latin", 56), ("Spanish", "Te quiero", "latin", 26),
        ("Nahuatl", "Nimitztlazohtla", "latin", 5), ("English", "I love you", "latin", 4)]),
    "BRA": dict(name="Brazil", center=(-10.0, -52.0), R=25, dx=260, langs=[
        ("Portuguese", "Eu te amo", "latin", 62), ("Portuguese", "Amo você", "latin", 24),
        ("German", "Ich liebe dich", "latin", 3), ("Italian", "Ti amo", "latin", 3),
        ("Japanese", "愛してる", "jp", 2), ("English", "I love you", "latin", 4)]),
    "FRA": dict(name="France", center=(46.6, 2.5), R=8, dx=230, langs=[
        ("French", "Je t'aime", "latin", 72), ("Arabic", "أحبك", "arab", 8),
        ("Portuguese", "Eu te amo", "latin", 4), ("Occitan", "T'aimi", "latin", 2),
        ("Breton", "Da garout a ran", "latin", 2), ("English", "I love you", "latin", 6)]),
    "DEU": dict(name="Germany", center=(51.0, 10.3), R=5, dx=210, langs=[
        ("German", "Ich liebe dich", "latin", 76), ("Turkish", "Seni seviyorum", "latin", 7),
        ("Russian", "Я тебя люблю", "latin", 5), ("Polish", "Kocham cię", "latin", 4),
        ("Arabic", "أحبك", "arab", 3), ("Kurdish", "Ez ji te hez dikim", "latin", 2),
        ("English", "I love you", "latin", 3)]),
    "ESP": dict(name="Spain", center=(40.0, -3.7), R=7, dx=230, langs=[
        ("Spanish", "Te quiero", "latin", 78), ("Catalan", "T'estimo", "latin", 9),
        ("Galician", "Quérote", "latin", 4), ("Basque", "Maite zaitut", "latin", 2),
        ("English", "I love you", "latin", 4)]),
    "ITA": dict(name="Italy", center=(42.5, 12.5), R=8, dx=200, langs=[
        ("Italian", "Ti amo", "latin", 80), ("Italian", "Ti voglio bene", "latin", 6),
        ("Romanian", "Te iubesc", "latin", 3), ("Albanian", "Të dua", "latin", 2),
        ("Arabic", "أحبك", "arab", 2)]),
    "GBR": dict(name="United Kingdom", center=(53.5, -2.2), R=7, dx=210, langs=[
        ("English", "I love you", "latin", 86), ("Polish", "Kocham cię", "latin", 2),
        ("Punjabi", "ਮੈਂ ਤੈਨੂੰ ਪਿਆਰ ਕਰਦਾ ਹਾਂ", "guru", 2), ("Welsh", "Rwy'n dy garu di", "latin", 1),
        ("Scottish Gaelic", "Tha gaol agam ort", "latin", 1)]),
    "NGA": dict(name="Nigeria", center=(9.5, 8.1), R=8, dx=260, langs=[
        ("English", "I love you", "latin", 30), ("Hausa", "Ina son ka", "latin", 25),
        ("Yoruba", "Mo nifẹ rẹ", "latin", 18), ("Igbo", "Ahụrụ m gị n'anya", "latin", 15),
        ("Nigerian Pidgin", "I dey love you", "latin", 10)]),
    "EGY": dict(name="Egypt", center=(26.8, 30.2), R=8, dx=240, langs=[
        ("Arabic (Egyptian)", "بحبك", "arab", 60), ("Arabic (Egyptian)", "أنا بحبك", "arab", 22),
        ("Arabic", "أحبك", "arab", 10), ("English", "I love you", "latin", 5),
        ("French", "Je t'aime", "latin", 3)]),
    "TUR": dict(name="Turkey", center=(39.0, 35.0), R=10, dx=230, langs=[
        ("Turkish", "Seni seviyorum", "latin", 82), ("Kurdish", "Ez ji te hez dikim", "latin", 10),
        ("Arabic", "أحبك", "arab", 3), ("English", "I love you", "latin", 5)]),
    "SAU": dict(name="Saudi Arabia", center=(24.0, 45.0), R=12, dx=240, langs=[
        ("Arabic", "أحبك", "arab", 80), ("Arabic", "أنا أحبك", "arab", 12),
        ("English", "I love you", "latin", 5), ("Urdu", "میں تم سے محبت کرتا ہوں", "arab", 3)]),
    "RUS": dict(name="Russia", center=(58.0, 62.0), R=45, dx=280, langs=[
        ("Russian", "Я тебя люблю", "latin", 78), ("Russian", "Люблю тебя", "latin", 12),
        ("Tatar", "Мин сине яратам", "latin", 4), ("Bashkir", "Мин һине яратам", "latin", 2),
        ("Ukrainian", "Я тебе кохаю", "latin", 3), ("English", "I love you", "latin", 1)]),
    "IND": dict(name="India", center=(22.5, 79.0), R=18, dx=430, langs=[
        ("Hindi", "मुझे तुमसे प्यार है", "deva", 30), ("English", "I love you", "latin", 10),
        ("Bengali", "আমি তোমাকে ভালোবাসি", "beng", 9), ("Marathi", "माझं तुझ्यावर प्रेम आहे", "deva", 8),
        ("Telugu", "నిన్ను ప్రేమిస్తున్నాను", "telu", 8), ("Tamil", "நான் உன்னை காதலிக்கிறேன்", "taml", 7),
        ("Gujarati", "હું તને પ્રેમ કરું છું", "gujr", 6), ("Urdu", "میں تم سے محبت کرتا ہوں", "arab", 6),
        ("Kannada", "ನಿನ್ನನ್ನು ಪ್ರೀತಿಸುತ್ತೇನೆ", "knda", 5), ("Malayalam", "ഞാൻ നിന്നെ സ്നേഹിക്കുന്നു", "mlym", 4),
        ("Punjabi", "ਮੈਂ ਤੈਨੂੰ ਪਿਆਰ ਕਰਦਾ ਹਾਂ", "guru", 4)]),
    "PAK": dict(name="Pakistan", center=(30.0, 70.0), R=9, dx=300, langs=[
        ("Punjabi", "ਮੈਂ ਤੈਨੂੰ ਪਿਆਰ ਕਰਦਾ ਹਾਂ", "guru", 22), ("Urdu", "میں تم سے محبت کرتا ہوں", "arab", 25),
        ("Pashto", "زه تا سره مینه کوم", "arab", 14), ("Sindhi", "مان توهان سان پيار ڪريان ٿو", "arab", 10),
        ("English", "I love you", "latin", 6)]),
    "BGD": dict(name="Bangladesh", center=(23.8, 90.2), R=4, dx=300, langs=[
        ("Bengali", "আমি তোমাকে ভালোবাসি", "beng", 90), ("English", "I love you", "latin", 6)]),
    "CHN": dict(name="China", center=(34.5, 104.0), R=25, dx=230, langs=[
        ("Mandarin", "我爱你", "sc", 52), ("Mandarin", "我喜欢你", "sc", 18),
        ("Cantonese", "我鍾意你", "sc", 8), ("Wu (Shanghainese)", "阿拉爱侬", "sc", 7),
        ("Uyghur", "مەن سېنى ياخشى كۆرىمەن", "arab", 3), ("English", "I love you", "latin", 2)]),
    "JPN": dict(name="Japan", center=(36.2, 138.0), R=12, dx=210, langs=[
        ("Japanese", "愛してる", "jp", 40), ("Japanese", "大好き", "jp", 26),
        ("Japanese", "あなたが好きです", "jp", 24), ("Korean", "사랑해", "kr", 3),
        ("Chinese", "我爱你", "sc", 3), ("English", "I love you", "latin", 4)]),
    "KOR": dict(name="South Korea", center=(36.5, 127.9), R=4, dx=200, langs=[
        ("Korean", "사랑해", "kr", 55), ("Korean", "사랑해요", "kr", 30),
        ("English", "I love you", "latin", 8), ("Chinese", "我爱你", "sc", 3)]),
    "IDN": dict(name="Indonesia", center=(-2.5, 117.5), R=25, dx=260, langs=[
        ("Indonesian", "Aku cinta kamu", "latin", 45), ("Indonesian", "Aku sayang kamu", "latin", 25),
        ("Javanese", "Aku tresna marang kowe", "latin", 12), ("Sundanese", "Abdi bogoh ka anjeun", "latin", 7),
        ("English", "I love you", "latin", 3)]),
}
DEFAULT_TOUR = ["USA", "BRA", "FRA", "DEU", "NGA", "IND", "CHN", "JPN"]
ASIA = (24.0, 100.0)                      # where the video ends: globe facing Asia


# --------------------------------------------------------------------------- #
#  Geometry helpers
# --------------------------------------------------------------------------- #
def ll2v(lat, lon):
    la, lo = np.radians(lat), np.radians(lon)
    return np.array([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)])


def v2ll(v):
    v = v / np.linalg.norm(v)
    return math.degrees(math.asin(max(-1, min(1, v[2])))), math.degrees(math.atan2(v[1], v[0]))


def east_north(lat, lon):
    la, lo = np.radians(lat), np.radians(lon)
    e = np.stack([-np.sin(lo), np.cos(lo), np.zeros_like(lo)], -1)
    n = np.stack([-np.sin(la) * np.cos(lo), -np.sin(la) * np.sin(lo), np.cos(la)], -1)
    return e, n


def slerp_geo(a, b, u):
    va, vb = ll2v(*a), ll2v(*b)
    om = math.acos(max(-1, min(1, float(va @ vb))))
    if om < 1e-6:
        return a
    return v2ll((math.sin((1 - u) * om) * va + math.sin(u * om) * vb) / math.sin(om))


def ang_deg(a, b):
    return math.degrees(math.acos(max(-1, min(1, float(ll2v(*a) @ ll2v(*b))))))


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def make_cam(lat, lon, dist, tilt, look):
    """Camera orbits the target point; look=0 -> looks at globe centre, look=1 -> at the surface."""
    T = ll2v(lat, lon)
    _, N = east_north(np.array(lat), np.array(lon))
    th = math.radians(tilt)
    cam = look * T + dist * (math.cos(th) * T - math.sin(th) * N)
    fwd = look * T - cam
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, N)
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    return cam, fwd, right, up


def blend(s):
    """s=0 far globe view  ->  s=1 low tilted fly-over view."""
    s = smooth(s)
    dist = math.exp((1 - s) * math.log(FAR_DIST) + s * math.log(NEAR_DIST))
    return dist, NEAR_TILT * s, s


# --------------------------------------------------------------------------- #
#  World data
# --------------------------------------------------------------------------- #
def load_world_geoms():
    path = DATA_DIR / "ne_110m_admin_0_countries.geojson"
    if not path.exists():
        DATA_DIR.mkdir(exist_ok=True)
        print("  downloading country borders ...", flush=True)
        urllib.request.urlretrieve(GEOJSON_URL, path)
    gj = json.loads(path.read_text(encoding="utf-8"))
    return {f["properties"]["ADM0_A3"]: shape(f["geometry"]) for f in gj["features"]}


class World:
    def __init__(self, codes, geoms):
        n = 42000
        i = np.arange(n) + 0.5
        lat = np.degrees(np.arcsin(1 - 2 * i / n))
        lon = (i * 137.50776405) % 360 - 180
        from shapely.ops import unary_union
        land = np.zeros(n, bool)
        for g in geoms.values():
            minx, miny, maxx, maxy = g.bounds
            m = (lon >= minx) & (lon <= maxx) & (lat >= miny) & (lat <= maxy)
            land[m] |= contains_xy(g, lon[m], lat[m])
        self.lat, self.lon = lat[land], lon[land]
        self.P = ll2v(self.lat, self.lon) if False else np.stack(
            [np.cos(np.radians(self.lat)) * np.cos(np.radians(self.lon)),
             np.cos(np.radians(self.lat)) * np.sin(np.radians(self.lon)),
             np.sin(np.radians(self.lat))], 1)
        self.target = np.zeros(len(self.lat), bool)
        for c in codes:
            self.target |= contains_xy(geoms[c], self.lon, self.lat)
        self.phase = np.random.RandomState(7).uniform(0, 6.28, len(self.lat))
        self.labels = self._build_labels(codes, geoms)
        self.arrive, self.off, self.arrive_max = np.zeros(len(self.lat)), np.zeros((len(self.lat), 3)), 0.0

    def setup_arrival(self, intro):
        """Random landing time + start-in-space offset for every dot (the 'collect' effect)."""
        rng = np.random.RandomState(11)
        rank = rng.permutation(len(self.lat)) / len(self.lat)
        self.arrive = (rank - START_FILL) / (1 - START_FILL) * intro * 0.98
        d = self.P * 0.8 + rng.normal(size=self.P.shape) * 0.9
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        self.off = d * rng.uniform(0.45, 1.8, (len(self.lat), 1))
        self.arrive_max = intro * 0.98 + 0.01

    # ---- text labels: a staggered lattice inside each country polygon ------ #
    def _build_labels(self, codes, geoms):
        P, E, N, sid, scl, col = [], [], [], [], [], []
        sprites, sprite_idx = [], {}
        for code in codes:
            cfg = COUNTRIES[code]
            rng = np.random.RandomState(abs(hash(code)) % (2 ** 31) if False else sum(map(ord, code)))
            lat0, lon0 = cfg["center"]
            R = cfg["R"]
            dy_deg = 80 / 111.19
            langs = cfg["langs"]
            wts = np.array([l[3] for l in langs], float)
            probs = wts / wts.sum()
            rank = np.argsort(-wts)
            colors = {}
            for pos, li in enumerate(rank):       # top language bright, minorities teal
                colors[li] = (255, 206, 232) if pos == 0 else (255, 104, 168) if pos < 3 else (108, 208, 214)
            cu = ll2v(lat0, lon0)
            rows = np.arange(lat0 - R, lat0 + R + 1e-6, dy_deg)
            for ri, la in enumerate(rows):
                if abs(la) > 82:
                    continue
                cl = max(math.cos(math.radians(la)), 0.25)
                dlon = (cfg["dx"] / 111.19) / cl
                lons = np.arange(lon0 - R / cl, lon0 + R / cl + 1e-6, dlon) + (ri % 2) * dlon / 2
                lons = lons + rng.uniform(-0.2, 0.2, len(lons)) * dlon
                las = np.full(len(lons), la) + rng.uniform(-0.1, 0.1, len(lons))
                lw = ((lons + 180) % 360) - 180
                ok = np.degrees(np.arccos(np.clip(np.stack(
                    [np.cos(np.radians(las)) * np.cos(np.radians(lw)),
                     np.cos(np.radians(las)) * np.sin(np.radians(lw)),
                     np.sin(np.radians(las))], 1) @ cu, -1, 1))) <= R
                ok &= contains_xy(geoms[code], lw, las)
                for la_i, lo_i in zip(las[ok], lw[ok]):
                    li = int(rng.choice(len(langs), p=probs))
                    lang, phrase, fkey, _ = langs[li]
                    k = (phrase, fkey)
                    if k not in sprite_idx:
                        f = font(fkey, 48)
                        l, t, r, b = f.getbbox(phrase)
                        im = Image.new("L", (r - l + 6, b - t + 6), 0)
                        ImageDraw.Draw(im).text((3 - l, 3 - t), phrase, font=f, fill=255)
                        sprite_idx[k] = len(sprites)
                        sprites.append(im)
                    spr = sprites[sprite_idx[k]]
                    world_w = spr.width * HW / 48
                    s = rng.uniform(0.85, 1.25) * (1.15 if li == rank[0] else 1.0)
                    s = min(s, 0.92 * (cfg["dx"] / 6371.0) / world_w)
                    s = max(s, 0.55)
                    la_a, lo_a = np.array(la_i), np.array(lo_i)
                    e, n = east_north(la_a, lo_a)
                    P.append(ll2v(la_i, lo_i)); E.append(e); N.append(n)
                    sid.append(sprite_idx[k]); scl.append(s); col.append(colors[li])
        return dict(P=np.array(P), E=np.array(E), N=np.array(N), sid=np.array(sid),
                    scale=np.array(scl), col=np.array(col, float), sprites=sprites)


# --------------------------------------------------------------------------- #
#  Camera timeline
# --------------------------------------------------------------------------- #
class Timeline:
    def __init__(self, codes, intro, dive, dwell, travel, outro, hold):
        self.codes, self.intro, self.dive = codes, intro, dive
        self.dwell, self.travel, self.outro, self.hold = dwell, travel, outro, hold
        self.cent = [COUNTRIES[c]["center"] for c in codes]
        self.drift = [clamp(COUNTRIES[c]["R"] * 0.12, 1.0, 4.0) for c in codes]
        self.t_dive = intro
        self.t_tour = intro + dive
        self.n = len(codes)
        self.t_outro = self.t_tour + self.n * dwell + (self.n - 1) * travel
        self.t_hold = self.t_outro + outro
        self.total = self.t_hold + hold

    def start(self, i):
        return (self.cent[i][0], self.cent[i][1] - self.drift[i] / 2)

    def end(self, i):
        return (self.cent[i][0], self.cent[i][1] + self.drift[i] / 2)

    def state(self, t):
        d = dict(ci=-1, u=0.0)
        if t < self.t_dive:                                   # ---- 0. LAND
            x = t / self.intro
            lat_e, lon_e = self.start(0)
            lat = lat_e * 0.55 + 9 * math.sin(t * 0.45) * (1 - x)
            lon = lon_e - 170 * (1 - x) ** 1.6
            d.update(lat=lat, lon=lon, dist=FAR_DIST, tilt=0.0, look=0.0, mode=0)
        elif t < self.t_tour:                                 # ---- 1. WORDS (dive)
            u = (t - self.t_dive) / self.dive
            lat_s, lon_s = self.start(0)[0] * 0.55, self.start(0)[1]
            lat, lon = slerp_geo((lat_s, lon_s), self.start(0), smooth(u))
            dist, tilt, look = blend(u)
            d.update(lat=lat, lon=lon, dist=dist, tilt=tilt, look=look, mode=1 if u < 0.5 else 2, ci=0)
        elif t < self.t_outro:                                # ---- 2. FLY-IN
            k = t - self.t_tour
            seg = self.dwell + self.travel
            i = min(int(k // seg), self.n - 1)
            r = k - i * seg
            if r <= self.dwell or i == self.n - 1:
                u = clamp(r / self.dwell)
                a, b = self.start(i), self.end(i)
                d.update(lat=a[0], lon=a[1] + (b[1] - a[1]) * u, ci=i, u=u)
                dist = NEAR_DIST
            else:
                u = (r - self.dwell) / self.travel
                a, b = self.end(i), self.start(i + 1)
                lat, lon = slerp_geo(a, b, smooth(u))
                lift = min(1.5, ang_deg(a, b) / 40.0)
                dist = NEAR_DIST + lift * math.sin(math.pi * u)
                d.update(lat=lat, lon=lon, ci=i if u < 0.5 else i + 1, u=0.0)
            d.update(dist=dist, tilt=NEAR_TILT, look=1.0, mode=2)
        elif t < self.t_hold:                                 # ---- 3. QUOTE (pull back)
            u = (t - self.t_outro) / (self.t_hold - self.t_outro)
            lat, lon = slerp_geo(self.end(self.n - 1), ASIA, smooth(u))
            dist, tilt, look = blend(1 - u)
            d.update(lat=lat, lon=lon, dist=dist, tilt=tilt, look=look, mode=3, ci=-1)
        else:
            d.update(lat=ASIA[0], lon=ASIA[1] + 2.2 * (t - self.t_hold), dist=FAR_DIST,
                     tilt=0.0, look=0.0, mode=3, ci=-1)
        d["text_a"] = clamp((1.9 - d["dist"]) / 0.55)
        d["dots_a"] = 0.14 + 0.86 * clamp((d["dist"] - 0.6) / 1.6)
        return d


# --------------------------------------------------------------------------- #
#  3D drawing: dots + text labels
# --------------------------------------------------------------------------- #
OFFS = {0: [(0, 0)],
        1: [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)],
        2: [(dx, dy) for dx in range(-2, 3) for dy in range(-2, 3) if dx * dx + dy * dy <= 5]}


def project(Q, cam, fwd, right, up):
    v = Q - cam
    z = v @ fwd
    return VCX + FOCAL * (v @ right) / z, VCY - FOCAL * (v @ up) / z, z


FLIGHT = 1.3          # seconds a dot spends flying in from space before it settles on the globe
START_FILL = 0.55     # share of land already filled at t=0 (video starts at 7,680 / 23,733)


def draw_dots(world, cam, fwd, right, up, t, alpha):
    """Land dots.  During the intro every dot drifts in from space and 'collects' on the globe."""
    P = world.P
    if t < world.arrive_max:
        prog = np.clip((t - world.arrive + FLIGHT) / FLIGHT, 0, 1)      # 0 unborn -> 1 settled
        idx = np.nonzero(prog > 0)[0]
        pr = prog[idx]
        e = pr * pr * (3 - 2 * pr)
        Q = P[idx] + world.off[idx] * (1 - e)[:, None]
        fly = pr < 1
    else:
        idx, Q, pr, fly = np.arange(len(P)), P, np.ones(len(P)), np.zeros(len(P), bool)
    vis = Q @ cam > 1.002
    if fly.any():                                   # flying dots: hidden only if the globe is in the way
        d = Q - cam
        s_ = np.clip(-(d @ cam) / (d * d).sum(1), 0, 1)
        occl = np.linalg.norm(cam + s_[:, None] * d, axis=1) < 0.995
        vis = np.where(fly, ~occl, vis)
    sel = np.nonzero(vis)[0]
    idx, Q, pr, fly = idx[sel], Q[sel], pr[sel], fly[sel]
    sx, sy, z = project(Q, cam, fwd, right, up)
    ok = (z > 0.03) & (sx > 2) & (sx < VW - 3) & (sy > 2) & (sy < VH - 3)
    idx, Q, pr, fly, sx, sy, z = idx[ok], Q[ok], pr[ok], fly[ok], sx[ok], sy[ok], z[ok]
    n = cam - Q
    cosi = np.where(fly, 0.7, (Q * n).sum(1) / np.linalg.norm(n, axis=1))
    tw = 0.88 + 0.12 * np.sin(t * 2.5 + world.phase[idx])
    inten = (0.22 + 0.78 * cosi) * alpha * tw
    base = np.where(world.target[idx, None], DOT_TARGET, DOT_OTHER).astype(np.float32)
    if t < world.arrive_max:
        age = np.clip(t - world.arrive[idx], 0, None)
        flash = 1 + 1.6 * np.exp(-age / 0.2) * (~fly)          # sparkle when a dot lands
        base = np.where(fly[:, None], np.array([150, 205, 215], np.float32), base)   # teal specks in flight
        inten = np.where(fly, (0.3 + 0.7 * pr) * 0.9 * alpha, inten * flash)
    colf = base * inten[:, None]
    img = np.zeros((VH, VW, 3), np.float32)
    rad = np.clip(0.0036 * FOCAL / z, 0.9, 3.2)
    bucket = np.where(rad < 1.35, 0, np.where(rad < 2.2, 1, 2))
    xi, yi = sx.astype(int), sy.astype(int)
    for b, offs in OFFS.items():
        m0 = bucket == b
        xs, ys, cs = xi[m0], yi[m0], colf[m0]
        for dx, dy in offs:
            X, Y = xs + dx, ys + dy
            m = (X >= 0) & (X < VW) & (Y >= 0) & (Y < VH)
            img[Y[m], X[m]] = np.maximum(img[Y[m], X[m]], cs[m])
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def draw_labels(layer, lab, cam, fwd, right, up, alpha):
    P = lab["P"]
    z = (P - cam) @ fwd
    idx = np.nonzero((P @ cam > 1.003) & (z > 0.03))[0]
    if idx.size == 0:
        return 0
    Pv = P[idx]
    sx, sy, zv = project(Pv, cam, fwd, right, up)
    m = (sx > -140) & (sx < VW + 140) & (sy > -60) & (sy < VH + 60)
    idx, Pv, sx, sy, zv = idx[m], Pv[m], sx[m], sy[m], zv[m]
    if idx.size == 0:
        return 0
    eps = 0.004
    ex, ey, _ = project(Pv + eps * lab["E"][idx], cam, fwd, right, up)
    nx, ny, _ = project(Pv + eps * lab["N"][idx], cam, fwd, right, up)
    kx = np.hypot(ex - sx, ey - sy) / eps          # px per radian along east
    ky = np.hypot(nx - sx, ny - sy) / eps          # px per radian along north (foreshortened)
    nrm = cam - Pv
    cosi = (Pv * nrm).sum(1) / np.linalg.norm(nrm, axis=1)
    a = np.clip(cosi * 2.6, 0, 1) * np.clip(1.5 - zv, 0.1, 1.0) * alpha
    drawn = 0
    for j in np.argsort(-zv):
        if a[j] < 0.04:
            continue
        spr = lab["sprites"][lab["sid"][idx[j]]]
        s = lab["scale"][idx[j]] * HW / 48
        sw, sh = spr.width * s * kx[j], spr.height * s * ky[j]
        if sh < 3.5 or sw < 6 or sw > VW * 1.3:
            continue
        mk = spr.resize((max(1, int(sw)), max(1, int(sh))), Image.LANCZOS)
        col = tuple(int(c * a[j]) for c in lab["col"][idx[j]])
        x0, y0 = int(sx[j] - mk.width / 2), int(sy[j] - mk.height / 2)
        layer.paste(col, (x0, y0, x0 + mk.width, y0 + mk.height), mk)
        drawn += 1
    return drawn


# --------------------------------------------------------------------------- #
#  UI chrome (window, caption, code editor, HUD)
# --------------------------------------------------------------------------- #
def build_static():
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # ---------------- VS Code window (bottom third) ----------------
    T, SB = CODE_TOP, H - 24
    d.rectangle((0, T, W, H), fill=(30, 30, 30))
    d.rectangle((0, T, W, T + 28), fill=(50, 50, 51))
    for i, c in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
        d.ellipse((12 + i * 19, T + 9, 22 + i * 19, T + 19), fill=c)
    d.text((W // 2 + 20, T + 14), "languages.py \u2014 i_love_you_globe \u2014 Visual Studio Code",
           font=font("regular", 12), fill=(170, 170, 175), anchor="mm")
    d.rectangle((0, T + 28, 44, SB), fill=(51, 51, 51))                    # activity bar
    d.line((0, T + 48, 0, T + 76), fill=(255, 255, 255), width=2)
    for i in range(4):
        y = T + 62 + i * 44
        col = (225, 225, 225) if i == 0 else (125, 125, 125)
        d.rounded_rectangle((12, y - 10, 32, y + 10), 3, outline=col, width=2)
    d.rectangle((44, T + 28, 176, SB), fill=(37, 37, 38))                  # explorer
    f = font("regular", 11)
    d.text((56, T + 46), "EXPLORER", font=f, fill=(190, 190, 195), anchor="lm")
    d.text((52, T + 70), "\u2304 I-LOVE-YOU-GLOBE", font=font("regular", 11), fill=(230, 230, 235), anchor="lm")
    for i, name in enumerate(["languages.py", "countries.py", "globe.py", "main.py"]):
        y = T + 96 + i * 24
        if i == 0:
            d.rectangle((44, y - 12, 176, y + 12), fill=(55, 55, 61))
        d.text((66, y), name, font=font("regular", 12), fill=(235, 235, 240) if i == 0 else (175, 175, 180), anchor="lm")
    d.rectangle((176, T + 28, W, T + 62), fill=(37, 37, 38))              # tab row
    d.rectangle((176, T + 28, 322, T + 62), fill=(30, 30, 30))
    d.line((176, T + 28, 322, T + 28), fill=PINK, width=2)
    d.text((190, T + 45), "py", font=font("mono", 12), fill=(86, 156, 214), anchor="lm")
    d.text((212, T + 45), "languages.py", font=font("regular", 12), fill=(235, 235, 240), anchor="lm")
    d.text((345, T + 45), "globe.py", font=font("regular", 12), fill=(140, 140, 145), anchor="lm")
    d.rectangle((0, SB, W, H), fill=(0, 122, 204))                        # status bar
    d.text((12, SB + 12), "main*      0 errors      live", font=font("regular", 11), fill=(255, 255, 255), anchor="lm")
    d.text((W - 300, SB + 12), "UTF-8      Python", font=font("regular", 11), fill=(255, 255, 255), anchor="lm")
    return img


def heart(d, cx, cy, s, fill):
    d.ellipse((cx - s, cy - s * 0.9, cx, cy + s * 0.1), fill=fill)
    d.ellipse((cx, cy - s * 0.9, cx + s, cy + s * 0.1), fill=fill)
    d.polygon([(cx - s * 0.98, cy - s * 0.25), (cx + s * 0.98, cy - s * 0.25), (cx, cy + s * 1.05)], fill=fill)


def build_code_lines(codes):
    rows = [("English", "I love you", "latin", 3280), ("Arabic", "أحبك", "arab", 2466),
            ("Portuguese", "Eu te amo", "latin", 1709), ("Spanish", "Te amo", "latin", 1665),
            ("Mandarin (simplified)", "我爱你", "sc", 1502)]
    seen = {r[0] for r in rows}
    for c in codes:
        for lang, phrase, key, w in COUNTRIES[c]["langs"]:
            if lang not in seen:
                seen.add(lang)
                rows.append((lang, phrase, key, int(w * 31 + 18)))
    K, S, Nn, G = (126, 168, 255), (236, 168, 112), (192, 136, 255), (118, 108, 130)
    lines = [[("LANGUAGES = [", G, None)]]
    for lang, phrase, key, n in rows:
        lines.append([("    {", G, None), ('"lang"', K, None), (": ", G, None), (f'"{lang}"', S, None),
                      (", ", G, None), ('"text"', K, None), (": ", G, None), ('"', S, None), (phrase, S, key), ('"', S, None),
                      (", ", G, None), ('"n"', K, None), (": ", G, None), (str(n), Nn, None), ("},", G, None)])
    lines.append([("]", G, None)])
    lines.append([("# 189 languages \u2192 23,733 sentences \u2192 one world", (110, 150, 126), None)])
    return lines


def draw_code(img, lines, frac, t):
    d = ImageDraw.Draw(img)
    mono = font("mono", 13)
    totals = [sum(len(s[0]) for s in ln) for ln in lines]
    typed = int(sum(totals) * clamp(frac))
    done, k = 0, 0
    for k, tt in enumerate(totals):
        if typed <= done + tt:
            break
        done += tt
    col_in_line = typed - done
    first = max(0, k - 9)
    y = CODE_TOP + 62 + 26
    for li in range(first, k + 1):
        if li == k:
            d.rectangle((177, y - 13, W, y + 13), fill=(38, 38, 40))
        d.text((200, y), str(li + 1), font=mono, fill=(210, 210, 215) if li == k else (110, 110, 118), anchor="rm")
        x, left = 214, (col_in_line if li == k else 10 ** 6)
        for text, color, fk in lines[li]:
            if left <= 0:
                break
            seg = text[:left]
            left -= len(text)
            f = font(fk, 13) if fk and fk != "latin" else mono
            d.text((x, y), seg, font=f, fill=color, anchor="lm")
            x += f.getlength(seg)
            if x > W - 6:
                break
        if li == k and int(t * 2.5) % 2 == 0:
            d.rectangle((x + 1, y - 9, x + 3, y + 9), fill=(240, 240, 245))
        y += 27
    d.text((W - 18, H - 12), f"Ln {k + 1}, Col {col_in_line + 1}", font=font("regular", 11), fill=(255, 255, 255), anchor="rm")


def hud(img, st, t, tl, codes):
    d = ImageDraw.Draw(img)
    lab, num, tot = font("regular", 13), font("latin", 38), font("regular", 16)
    if t < tl.t_dive:
        x = t / tl.intro
        sent = int(7680 + (23410 - 7680) * x)
        steps = [(0, 4), (.12, 5), (.25, 6), (.38, 12), (.52, 68), (.66, 125), (.80, 181), (.93, 189)]
        langs = [v for f_, v in steps if x >= f_][-1]
    else:
        sent = int(min(SENT_TOTAL, 23410 + (SENT_TOTAL - 23410) * (t - tl.t_dive) / tl.dive))
        langs = LANG_TOTAL
    for y, name, val, total in ((48, "sentences", f"{sent:,}", f"/ {SENT_TOTAL:,}"),
                                (114, "languages", str(langs), f"/ {LANG_TOTAL}")):
        d.text((38, y), name, font=lab, fill=GRAY, anchor="lm")
        d.text((38, y + 26), val, font=num, fill=(250, 247, 255), anchor="lm")
        d.text((44 + num.getlength(val), y + 32), total, font=tot, fill=DIM, anchor="lm")
    # mode dots + timer
    mode = st["mode"]
    x = 36
    f = font("regular", 12)
    for i, name in enumerate(MODES):
        on = i == mode
        d.ellipse((x, 824, x + 8, 832), fill=PINK if on else None, outline=PINK if on else (84, 76, 96))
        d.text((x + 14, 828), name, font=f, fill=(228, 224, 238) if on else DIM, anchor="lm")
        x += 14 + f.getlength(name) + 22
    d.text((W - 20, 828), f"{int(t // 60):02d}:{int(t % 60):02d}", font=font("mono", 12), fill=GRAY, anchor="rm")
    # country pill
    if st["ci"] >= 0 and mode == 2 and st["text_a"] > 0.5:
        cfg = COUNTRIES[codes[st["ci"]]]
        names = []
        for lg in sorted(cfg["langs"], key=lambda l: -l[3]):
            if lg[0].split(" (")[0] not in names:
                names.append(lg[0].split(" (")[0])
        txt = f"{cfg['name'].upper()}   \u00b7   " + " \u00b7 ".join(names[:4])
        pf = font("latin", 14)
        w = pf.getlength(txt) + 36
        x0 = W / 2 - w / 2
        d.rounded_rectangle((x0, 763, x0 + w, 795), 16, fill=(24, 12, 30), outline=(120, 40, 90))
        d.ellipse((x0 + 14, 775, x0 + 22, 783), fill=PINK)
        d.text((x0 + 30, 779), txt, font=pf, fill=(250, 220, 238), anchor="lm")
    # closing quote + button
    if mode == 3 and t >= tl.t_hold - tl.outro * 0.3:
        qa = smooth((t - (tl.t_hold - tl.outro * 0.3)) / 1.0)
        qf = font("serif_i", 21)
        c = int(225 * qa)
        d.text((W / 2, 683), "Every country says it differently.", font=qf, fill=(c, c, c + 8 if c < 247 else 255), anchor="mm")
        d.text((W / 2, 715), "Every heart means the same.", font=qf, fill=(c, c, c + 8 if c < 247 else 255), anchor="mm")
        if t >= tl.t_hold + 0.4:
            ba = smooth((t - tl.t_hold - 0.4) / 0.6)
            bf = font("latin", 16)
            col = (int(255 * ba), int(70 * ba), int(140 * ba))
            tx = "Comment      for the globe"
            bw = bf.getlength(tx) + 44
            x0 = W / 2 - bw / 2
            d.rounded_rectangle((x0, 747, x0 + bw, 779), 16, fill=col)
            d.text((x0 + 22, 763), "Comment", font=bf, fill=(int(255 * ba),) * 3, anchor="lm")
            hx = x0 + 22 + bf.getlength("Comment ") + 12
            heart(d, hx, 762, 6, (int(255 * ba),) * 3)
            d.text((hx + 12, 763), "for the globe", font=bf, fill=(int(255 * ba),) * 3, anchor="lm")


# --------------------------------------------------------------------------- #
#  Frame renderer
# --------------------------------------------------------------------------- #
class Renderer:
    def __init__(self, codes, args):
        geoms = load_world_geoms()
        missing = [c for c in codes if c not in geoms]
        if missing:
            sys.exit(f"Country code(s) not in Natural Earth data: {missing}")
        print("Building globe dots and text labels ...", flush=True)
        self.world = World(codes, geoms)
        print(f"  {len(self.world.lat):,} land dots, {len(self.world.labels['P']):,} text labels", flush=True)
        self.codes = codes
        self.tl = Timeline(codes, args.intro, args.dive, args.dwell, args.travel, args.outro, args.hold)
        self.world.setup_arrival(args.intro)
        self.static = build_static()
        self.lines = build_code_lines(codes)

    def frame(self, t):
        st = self.tl.state(t)
        cam, fwd, right, up = make_cam(st["lat"], st["lon"], st["dist"], st["tilt"], st["look"])
        vp = Image.new("RGB", (VW, VH), VBG)
        layer = Image.new("RGB", (VW, VH), (0, 0, 0))
        far = st["look"] < 0.7
        if far:  # sphere body + glowing rim
            dc = float(np.linalg.norm(cam))
            ox, oy, _ = project(np.zeros(3), cam, fwd, right, up)
            r = FOCAL / math.sqrt(max(dc * dc - 1, 1e-3))
            ImageDraw.Draw(vp).ellipse((ox - r, oy - r, ox + r, oy + r), fill=(12, 8, 19))
            a = clamp(1 - st["look"] * 1.4)
            ImageDraw.Draw(layer).ellipse((ox - r, oy - r, ox + r, oy + r),
                                          outline=(int(150 * a), int(46 * a), int(96 * a)), width=3)
        dots = draw_dots(self.world, cam, fwd, right, up, t, st["dots_a"])
        vp = ImageChops.add(vp, ImageChops.add(dots, dots.filter(ImageFilter.GaussianBlur(2.4))))
        if st["text_a"] > 0.02:
            draw_labels(layer, self.world.labels, cam, fwd, right, up, st["text_a"])
        vp = ImageChops.add(vp, layer)
        vp = ImageChops.add(vp, layer.filter(ImageFilter.GaussianBlur(5)))
        img = self.static.copy()
        img.paste(vp, (VX0, VY0))
        hud(img, st, t, self.tl, self.codes)
        draw_code(img, self.lines, t / self.tl.t_outro, t)
        return img


def find_ffmpeg():
    p = shutil.which("ffmpeg")
    if p:
        return p
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        sys.exit("ffmpeg not found - install it (https://ffmpeg.org) and make sure it is on PATH.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--countries", nargs="+", default=DEFAULT_TOUR, metavar="ISO3",
                    help="countries to zoom into, in order (default: %(default)s)")
    ap.add_argument("--out", default="i_love_you_globe", help="output name (no extension)")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--intro", type=float, default=6.0, help="seconds of spinning globe")
    ap.add_argument("--dive", type=float, default=1.8, help="seconds of dive into the surface")
    ap.add_argument("--dwell", type=float, default=1.8, help="seconds spent on each country")
    ap.add_argument("--travel", type=float, default=0.9, help="seconds flying between countries")
    ap.add_argument("--outro", type=float, default=3.0, help="seconds pulling back to the globe")
    ap.add_argument("--hold", type=float, default=2.5, help="seconds holding the final frame")
    ap.add_argument("--stills", nargs="+", type=float, metavar="SEC", help="write PNG previews at these times")
    ap.add_argument("--frames", nargs=2, type=int, metavar=("A", "B"), help="render only frames A..B-1 (for chunked rendering)")
    ap.add_argument("--list", action="store_true", help="list supported country codes and exit")
    args = ap.parse_args()

    if args.list:
        for c, v in COUNTRIES.items():
            print(f"{c}  {v['name']:<16} " + ", ".join(dict.fromkeys(l[0] for l in v["langs"])))
        return
    codes = [c.upper() for c in args.countries]
    bad = [c for c in codes if c not in COUNTRIES]
    if bad:
        sys.exit(f"Unknown code(s) {bad}. Run with --list.")
    if not features.check("raqm"):
        print("! Pillow was built without libraqm: Arabic / Indic scripts may render unshaped.\n"
              "  Fix: pip install --upgrade pillow  (recent wheels include raqm)")

    r = Renderer(codes, args)
    total = r.tl.total
    print(f"Timeline: {total:.1f}s  |  tour: {' -> '.join(codes)}", flush=True)

    if args.stills:
        for s in args.stills:
            r.frame(s).save(f"{args.out}_{s:05.1f}s.png")
            print("wrote", f"{args.out}_{s:05.1f}s.png")
        return

    out = args.out + ".mp4"
    n = int(total * args.fps)
    f0, f1 = args.frames if args.frames else (0, n)
    cmd = [find_ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(args.fps), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
           "-preset", "medium", "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(f0, min(f1, n)):
        proc.stdin.write(r.frame(i / args.fps).tobytes())
        if i % args.fps == 0:
            print(f"\r  rendering {i / n * 100:5.1f}%", end="", flush=True)
    proc.stdin.close()
    proc.wait()
    print(f"\nDone -> {out}  ({n} frames, {total:.1f}s)")


if __name__ == "__main__":
    main()
