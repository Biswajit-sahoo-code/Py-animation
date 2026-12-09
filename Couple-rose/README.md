# Code With Love: pygame animations + VS Code reels

Two pygame animations, plus scripts that render them as 1080x1920 reels
(animation on top, VS Code typing the code below).

| File | What it is |
|---|---|
| `rose_animation.py` | Silhouette couple + rose: flash, outline trace, gradient fill wave, shimmer, quote |
| `neon_heart.py` | 3D neon heart: traced outline, unfolding rings, swing, heartbeat, sparks |
| `make_vscode_video.py` | Renders the rose animation as a 14 s reel (`rose_vscode_14s.mp4`) |
| `make_vscode_video_heart.py` | Renders the heart animation as a 14 s reel (`heart_vscode_14s.mp4`) |
| `rosellina.jpg` | Stand-in silhouette extracted from a video; replace with your original image |

## Setup

```bash
pip install -r requirements.txt
```

The reel scripts also need [ffmpeg](https://ffmpeg.org/download.html) on your PATH.

## Run

```bash
python rose_animation.py            # live window (Esc to quit)
python rose_animation.py --save     # writes rose_animation.mp4
python neon_heart.py                # live window
python make_vscode_video.py         # rose reel
python make_vscode_video_heart.py   # heart reel
```

Add `--preview` to either reel script to write a few PNG frames only.

## Notes

- Generated `.mp4` files are git-ignored; re-create them with the commands above.
- The VS Code panel uses DejaVu fonts on Linux and Consolas / Segoe UI on Windows.
