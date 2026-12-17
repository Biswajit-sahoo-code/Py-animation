# Gojo Terminal Sketch - Colour Edition (Python)

Draws a reference portrait of Gojo Satoru as a full-colour ASCII/Unicode sketch, stroke by stroke
like a human artist: construction lines -> face -> eyes -> hair -> hand -> clothing -> final shading.
Each character takes its colour from the reference image. It plays live in the terminal (24-bit ANSI)
and exports a 1920x1080, 30 FPS MP4 (~51 s).

## Files
| File | Purpose |
|---|---|
| `gojo_terminal_sketch_color.py` | the program |
| `gojo_terminal_sketch_color.mp4` | exported video |
| `requirements.txt` | Python dependencies |

## Installation (Windows 11 / VS Code)
1. Install Python 3.9+ from python.org (tick "Add Python to PATH").
2. Open the project folder in VS Code, then open a terminal (Ctrl+`).
3. Run:

        python -m venv .venv
        .venv\Scripts\activate
        pip install -r requirements.txt

   (macOS/Linux: `source .venv/bin/activate`)

## Running
Save the reference image in the same folder as `gojo.jpg`, then run:

    python gojo_terminal_sketch_color.py --image gojo.jpg

It first renders `gojo_terminal_sketch_color.mp4` (about 1-2 minutes), then plays the same
animation live in the terminal.

| Option | Meaning |
|---|---|
| `--image PATH` | reference image (default `gojo.jpg`) |
| `--out FILE.mp4` | output video name |
| `--no-video` | terminal playback only |
| `--no-terminal` | MP4 export only |
| `--seed N` | change small random variations |
| `--debug-masks` | save `debug_masks.png` (segmentation preview) and exit |

## Tips
- Needs a truecolor terminal; the VS Code integrated terminal and Windows Terminal both work.
- Maximise the VS Code terminal panel and zoom out (Ctrl+-) for a larger, finer live drawing; the grid auto-fits the window.
- Ctrl+C stops the live playback.
- Segmentation (hair/face/eyes/hand/clothing) is tuned to this specific reference image; other images need threshold tweaks in `Analysis`.
- MP4 encoding uses the FFmpeg bundled with `imageio-ffmpeg`; if unavailable it falls back to OpenCV (`mp4v`).
