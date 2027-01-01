# Wish Galaxy 2027

A New Year greeting film made in Python: a camera flies through a 3D universe of neon wishes and emojis, ending on **HAPPY NEW YEAR 2027!**

1080×1920 (9:16) · 30 fps · 33 s · no audio

## Features
- Floating 3D typography with real perspective and depth fading
- Orbiting, tilting camera
- Five hero greetings and a confetti finale
- Neon glow in eight colours

## Setup
You need Python 3, [FFmpeg](https://ffmpeg.org/) on your PATH and two fonts:
- **Liberation Serif Bold** (`LiberationSerif-Bold.ttf`)
- **Noto Color Emoji** (`NotoColorEmoji.ttf`)

```bash
pip install -r requirements.txt
```

The font settings (`SERIF` and `EMOJI`, near the top of `wish_galaxy.py`) are set for Linux. On Windows or macOS, change both to the full paths of your font files.

## Usage
```bash
python wish_galaxy.py wish_galaxy_2027.mp4      # full render
python wish_galaxy.py --stills 5.5,11,31.5      # preview frames
```

## Customise
| What | Where |
|---|---|
| Greetings | `PHRASES` |
| Big moments | `HEROES` |
| Camera path | `K` |
| Density | `scatter(...)` |

## Credits
**Neutron.py** · Instagram [@neutron.py](https://instagram.com/neutron.py) · [GitHub](https://github.com/Biswajit-sahoo-code)
