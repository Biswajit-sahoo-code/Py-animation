```
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Created by: Neutron.py
# Instagram: @neutron.py
# GitHub: github.com/Biswajit-sahoo-code
# Original project – Please credit the creator.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

# 💌 Love Letter – "I love you" Text-Portrait Video

Turn **one photo** into a portrait that is written entirely out of the words **"I love you" in 59 languages**, and
render it as a **22-second vertical video (720 × 1280)** – ready for Reels, Shorts or WhatsApp Status.

The **whole photo is used – nothing is cropped.** The portrait appears *out of the text itself* while the camera
zooms out, then a cursor visits the eye, lips, earring and hair, magnifying the words under it.

---

## ✨ What you get

| Time | What happens |
|------|--------------|
| 0 – 4.8 s | A giant glowing **"I love you"** (Gujarati / English / Telugu). The camera pulls back through a cloud of words – the portrait is already hidden inside the words and **appears as you zoom out**; the colours settle to the **true colours of your photo**. |
| 4.8 – 6 s | The full portrait, written in words. |
| 6 – 16 s | A cursor visits **eye → lips → earring → hair**. The camera glides in (~3×). A **magnifying word-lens** follows the cursor: the words under it grow, take a glowing colour (pink → red → orange → gold) and drift outward. A small tag names the **language of the word** under the cursor. A soft **bokeh** moment at 15 – 16.8 s. |
| 16 – 19.4 s | The camera pulls back out to the full portrait; captions appear. |
| 19.4 – 22 s | The video dives back into the giant "I love you", so it **loops seamlessly**. |

Under the picture there is a caption and a **code window that types itself** in sync with the video.

---

## 📦 Requirements

* **Python 3.9 or newer** (developed and tested with Python 3.12)
* The packages in `requirements.txt`:
  `opencv-python`, `numpy`, `Pillow (≥ 10.1)`, `fonttools`, `imageio-ffmpeg`
* **ffmpeg** – already covered by `imageio-ffmpeg`. If you have ffmpeg on your PATH, that one is used instead.
* **Internet connection on the first run** – only so that missing fonts (e.g. Telugu, Gujarati, Tamil …) can be
  downloaded once into a `fonts/` folder next to the script.
* About **0.5 GB RAM** with the default settings, and roughly **3 minutes** to render on an ordinary computer
  (measured on a single CPU core).

---

## 🚀 Install

```bash
# 1. (optional but recommended) create a virtual environment
python -m venv venv
# Windows:        venv\Scripts\activate
# macOS / Linux:  source venv/bin/activate

# 2. install the packages
pip install -r requirements.txt
```

## ▶️ Run

```bash
python love_letter_ascii.py --photo my_photo.jpg --out love_letter.mp4
```

That's it – you get `love_letter.mp4`. Progress is printed in the terminal.

Quick test (renders only the first 3 seconds):

```bash
python love_letter_ascii.py --photo my_photo.jpg --out test.mp4 --frames 90
```

---

## ⚙️ Options

| Option | Default | What it does |
|--------|---------|--------------|
| `--photo FILE` | *(required)* | Your photo (JPG / PNG …). Used **uncropped**. |
| `--out FILE` | `love_letter.mp4` | Output video. |
| `--row N` | `22` | Height of one text row in pixels. **Smaller = denser text and more words.** |
| `--world N` | `5400` | Height of the word mosaic in px (the width follows your photo). Bigger = crisper zoom but more RAM / time. Use e.g. `3600` for a wide photo or a slow computer. |
| `--eye x,y` `--lips x,y` `--earring x,y` `--hair x,y` | see below | Where the camera / cursor stops, as **fractions of the photo** (`0.28,0.29`). |
| `--still FILE.png` | – | Also save the text-portrait as a picture. |
| `--audio FILE` | – | Add a soundtrack (mp3 / m4a / wav). |
| `--duration S` | `22` | Video length in seconds (the whole timeline is stretched / squeezed). |
| `--fps N` | `30` | Frames per second. |
| `--seed N` | `7` | Random seed. Same seed = same word layout; change it for a different arrangement. |
| `--no-seg` | – | Don't dim the background (skip the person-mask step). |
| `--frames N` | – | Render only the first N frames (quick test). |
| `--snap 3.5,9` | – | Save single frames at those seconds as PNG files and exit – handy for checking one moment. |

Run `python love_letter_ascii.py --help` to see them all.

---

## 🖼️ Using your own photo

1. **Best results:** a portrait (vertical) photo, with the face in the upper-middle and a fairly plain
   background. Wide / landscape photos also work (the whole width is shown, with bars above and below).
2. **Camera stops.** The defaults are set for the sample photo. For another photo, tell the program where
   the stops are, as fractions of the photo's width and height:

   ```
   x_fraction = pixel_x / photo_width        y_fraction = pixel_y / photo_height
   ```

   Open your photo in any editor that shows pixel positions (Paint, GIMP, Photoshop, your phone's editor …),
   note the pixel position of the eye, lips, an earring / necklace (or any detail you like) and some hair, then:

   ```bash
   python love_letter_ascii.py --photo me.jpg --eye 0.30,0.28 --lips 0.45,0.40 --earring 0.20,0.45 --hair 0.15,0.65
   ```

   Tip: use `--snap 8.8,11,13,15` to check where each stop lands before rendering the full video.
3. **Background.** The program dims the background by estimating where the person is (GrabCut). If it cuts the
   person badly, add `--no-seg`.

---

## 🧠 How it works (short version)

1. **Mosaic** – about 6,000 words are laid out row by row over the photo. Dark areas get light, dim words;
   bright areas get bold, bright words. Two big images are made: the pastel word **cloud** and the **portrait** in
   the photo's colours, plus *mip pyramids* so zooming never shimmers.
2. **Camera** – a list of waypoints in time. Zoom and pan are one smooth motion because the zoom target stays
   anchored on screen.
3. **Word lens** – around the cursor every word is redrawn from a cached sprite, bigger and tinted. Each word is
   scaled with sub-pixel accuracy, so it stays crisp and moves smoothly.
4. **Frames** – stage → overlay (cursor, language tag, captions, HUD) → typing code window → piped to ffmpeg as H.264.

The code is fully commented – start reading at `main()` at the bottom of `love_letter_ascii.py`.

### Languages and fonts
The 59 languages are listed in the `LANGS` table at the top of the script (name, phrase, script). Add a line to add a
language. For every phrase the program picks the first font that really contains all its characters:
Crimson Text for Latin scripts, **Noto Sans** (auto-downloaded) for Indic, Arabic, Hebrew, Thai, Armenian, Georgian,
Ethiopic …, and a system CJK font for Chinese / Japanese / Korean. A language with no usable font is skipped
with a message.

---

## 🛠️ Troubleshooting

| Problem | Fix |
|---------|-----|
| `Please run: pip install fonttools` | `pip install -r requirements.txt` |
| `ffmpeg not found - falling back to OpenCV` | `pip install imageio-ffmpeg` (or install ffmpeg). The fallback still works but gives a bigger file and no audio. |
| Indian / Arabic words look broken or unjoined | Your Pillow was built without *libraqm* – run `pip install -U pillow`. |
| `skipping XYZ (no font with its glyphs)` | Connect to the internet once so the font can be downloaded, or install a font for that script. |
| Out of memory / too slow | Use a smaller mosaic: `--world 3600`. |
| Background is cut badly | Add `--no-seg`. |
| The camera / cursor stops are in the wrong place | Set `--eye`, `--lips`, `--earring`, `--hair` (see *Using your own photo*). |

---

## 📁 Files

```
love_letter_ascii.py   the whole program (heavily commented)
requirements.txt       Python packages
README.md              this file
fonts/                 created automatically – downloaded Noto fonts
```

---

```
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Created by: Neutron.py
# Instagram: @neutron.py
# GitHub: github.com/Biswajit-sahoo-code
# Original project – Please credit the creator.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```
