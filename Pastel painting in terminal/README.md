# Pastel Portrait Studio

## Install
1. Install Python 3.10+ and FFmpeg (Windows: `winget install ffmpeg`, macOS: `brew install ffmpeg`, Ubuntu: `sudo apt install ffmpeg`).
2. In this folder: `python -m venv .venv`, activate it (`.venv\Scripts\activate` or `source .venv/bin/activate`), then `pip install -r requirements.txt`.

Use a fresh environment: OpenCV 5 lacks the face detector file this code uses.

## Use another photo
    python render.py her_or_his_photo.jpg -o portrait.mp4
Options: `--style oil_pastel|impressionist|acrylic`, `--intensity 0.6-1.6`, `--speed 0.7-2.0`,
`--audio mymusic.mp3` (replaces the built-in score), `--face x,y,w,h` (if detection misses).

## Interactive mode
    python app.py

Best results: one person, front-facing, good light, head and shoulders, background that differs from the hair.

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Created by: Neutron.py
# Instagram: @neutron.py
# GitHub: github.com/Biswajit-sahoo-code
# Original project – Please credit the creator.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
