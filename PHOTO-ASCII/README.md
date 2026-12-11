# Living ASCII

Turn any photo into a **living portrait made of thousands of tiny characters**.
The characters fly in and assemble into your picture, **scatter away from your mouse cursor**,
spring back into place, and the face **blinks** now and then.

Built with Python, [pygame](https://www.pygame.org), NumPy and Pillow.

<!-- Add a demo: drag your video/GIF into the GitHub editor here, or use docs/demo.gif -->

## Features

- **Photo -> ASCII particles** - every bright cell of the picture becomes a character that has its own home position
- **Intro animation** - characters rain in from all directions, top of the picture first
- **Mouse interaction** - move to push and swirl them, click for a shock-wave, hold right click to pull them in
- **Blinking** - an eyelid sweeps through each eye every few seconds (sometimes a quick double blink)
- **Automatic eye finding** - saved clicks, or MediaPipe face landmarks, or a 4-click picker
- **Smart tone mapping** - local contrast, a vignette around the face and dimmed green foliage keep the subject readable
- **Frame-rate independent physics**, fully vectorised with NumPy
- Everything tweakable from a settings block at the top of one file

## Quick start

```bash
git clone https://github.com/Biswajit-sahoo-code/living-ascii.git
cd living-ascii
pip install -r requirements.txt

python living_ascii.py path/to/your_photo.png
```

With no argument it looks for `photo.png` in the current folder.
Needs Python 3.8+ (developed on 3.12).

### Controls

| Input | What it does |
|---|---|
| Move the mouse | Characters are pushed away and swirl around the cursor |
| Left click | Shock-wave burst |
| Hold right click | Pull characters toward the cursor |
| Mouse wheel | Bigger / smaller influence radius |
| `R` | Replay the intro |
| `S` | Save a screenshot (`living_ascii_1.png`, ...) |
| `H` | Show / hide the help text |
| `Esc` or `Q` | Quit |

## Blinking: how the eyes are found

The portrait needs to know where the eyes are. It tries, in this order:

1. **A saved file** next to the photo: `your_photo.eyes.json`
2. **MediaPipe face landmarks** (optional): `pip install mediapipe`.
   Newer MediaPipe versions download a small (~4 MB) face model once, then work offline.
3. **Nothing** - it prints a hint and runs without blinking. It never paints eyelids in the wrong place.

If automatic detection misses (side-on faces, sunglasses, cartoons, ...) use the **click picker**:

```bash
python living_ascii.py your_photo.png --pick-eyes
```

Click the **left corner** then the **right corner** of each eye, press `Enter`
(`Backspace` undoes a click). The positions are saved to `your_photo.eyes.json`
and used automatically from then on.

You can also write the numbers yourself in `your_photo.eyes.json`, for example:

```json
{"eyes": [[0.427, 0.498, 0.046, 0.022], [0.590, 0.478, 0.044, 0.019]]}
```

Each eye is `[centre x, centre y, half width, half height]` as fractions (0-1) of the square photo.
To turn blinking off set `BLINK = False` (or `EYES = []`) in `living_ascii.py`.

## Settings

All at the top of [`living_ascii.py`](living_ascii.py). The ones you will want first:

| Setting | Effect |
|---|---|
| `CELL_W, CELL_H`, `FONT_SIZE` | Character size. Smaller = more detail but slower |
| `RAMP` | The characters used, dark to bright |
| `GAMMA`, `LOCAL_CONTRAST` | Overall brightness and facial detail |
| `VIGNETTE`, `VIGNETTE_CENTER` | Dim the background around the face; set the centre to where the face is |
| `DIM_GREEN` | Dim green foliage behind the subject (set `0` for photos where green matters) |
| `CIRCLE_CROP` | Keep only a circular part of the photo |
| `BASE_COLOR`, `ACCENT_COLOR`, `BG_COLOR` | Colours (accent = characters currently displaced) |
| `REPEL`, `SWIRL`, `SPRING`, `DAMPING`, `MOUSE_RADIUS` | How the characters feel |
| `BLINK_EVERY`, `BLINK_SECONDS` | How often and how fast it blinks |
| `WIN_W, WIN_H` | Window size |

## How it works

1. **Tone map** - the photo is centre-cropped to a square, turned into a brightness grid, and shaped with
   local contrast, gamma, a face-centred vignette and (optionally) green-foliage dimming.
2. **Particles** - every lit grid cell becomes a particle: a character picked by brightness and a home position.
3. **Intro** - particles start scattered and fly home with a staggered delay.
4. **Physics** - each frame: a spring pulls every particle home, the mouse adds a push + swirl, and velocity is damped.
5. **Blink** - a second "eyes shut" copy of the photo is made (skin painted over the eyes). Each eye cell blends
   between the two as an eyelid sweeps from top to bottom.
6. **Render** - every `(character, brightness, colour)` is pre-rendered once, then blitted in one batch per frame.

The engine (`ParticleField`) is pure NumPy, so it can be tested and reused without pygame.

## Project layout

```
living_ascii.py     the whole program
minimal.py          ~100-line version - easiest place to start reading
test_engine.py      headless tests (no pygame, no photo needed)
requirements.txt    dependencies
```

Run the tests: `python -m unittest test_engine -v`

## Tips for good results

- Use a **clear, well-lit, front or three-quarter face** with a reasonably plain background.
- Square photos work best (others are centre-cropped).
- If it looks flat: lower `GAMMA` or raise `LOCAL_CONTRAST`. If the background is distracting: raise `VIGNETTE`.
- If it runs slowly: make the cells bigger (e.g. `CELL_W, CELL_H = 8, 12`, `FONT_SIZE = 13`).

## Troubleshooting

| Problem | Fix |
|---|---|
| `Image not found` | Put the photo next to the script as `photo.png`, or pass its path |
| No blinking, message says eyes not found | Run with `--pick-eyes`, or `pip install mediapipe` |
| MediaPipe "could not run" | The first run needs internet to fetch the face model; use `--pick-eyes` offline |
| Characters look squashed or clipped | Make `FONT_SIZE` match the cell size (`CELL_W, CELL_H`) |
| Low frame rate | Use bigger cells (see tips) |

## Privacy note

Photos and the `*.eyes.json` files generated from them are listed in `.gitignore`, so they are not
committed by accident.

## License

MIT - see [LICENSE](LICENSE). Copyright (c) 2026 Biswajit sahoo.
