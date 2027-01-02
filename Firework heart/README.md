# 💗 Firework Heart

A glowing heart drawn with firework trails, made entirely in Python.

By **Neutron.py** · [Instagram](https://instagram.com/neutron.py) · [GitHub](https://github.com/Biswajit-sahoo-code)

## Features

- A comet traces the heart, bursting into pink, white and lavender trails
- The traced outline stays lit and twinkles
- Vertical video output, ready for Reels

## Setup

Requires Python 3.8+. [FFmpeg](https://ffmpeg.org/download.html) is optional and gives a smaller MP4.

```bash
pip install -r requirements.txt
```

## Usage

```bash
python firework_heart.py          # 18 s heart video, 720x1280
python firework_heart.py --live   # preview in a window (Esc to quit)
```

## Customise

In `firework_heart.py`:

- `SPARKS_PER_FRAME`: trail density
- `LAP`: seconds for the comet to circle the heart
- `SCALE`: heart size
- `SECONDS`: video length
