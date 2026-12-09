# ASCII Eyes

Turns a video into a live ASCII animation using Python and pygame. The characters draw in at the start, like a line-art reveal, then play the video frame by frame.

## Demo

`ascii_eyes_vscode.mp4` shows the animation on top and the code being typed in VS Code below.

## Project structure

```
ascii-eyes/
├── ascii_eyes.py
├── 1000105898.mp4
├── ascii_eyes_vscode.mp4
├── README.md
└── requirements.txt
```

## Setup

```
pip install -r requirements.txt
```

## Run

1. Put `ascii_eyes.py` and `1000105898.mp4` in the same folder.
2. Run:

```
python ascii_eyes.py
```

Press **Esc** to close the window.

## Settings

Edit the block at the top of `ascii_eyes.py`:

| Setting | What it does |
|---|---|
| `VIDEO` | Path to the input video |
| `COLS` | ASCII characters per row (higher = more detail) |
| `FONT_SIZE` | Size of each character |
| `BG` / `INK` | Background and character colors |
| `INTRO` | Seconds for the draw-in effect |
| `RAMP` | Characters used, dark to bright |
| `HIDE_BLACKOUTS` | Holds the last frame during black flashes in the video |

## How it works

1. Finds and crops away the black bars around the video.
2. Shrinks each frame to a grid of `COLS` x rows and converts brightness to a character from `RAMP`.
3. Draws the grid with pygame, revealing each cell at a random moment during `INTRO`.
