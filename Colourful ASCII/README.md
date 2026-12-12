# ASCII Video Converter

Turns a video into a colourful ASCII video and keeps the original audio.

## Scripts
| File | Output |
|---|---|
| `ascii_video.py` | Standard, 160 characters per row |
| `ascii_video_hd.py` | HD, 320 characters per row (1920x1080 for 16:9 input) |
| `ascii_reel.py` | 1080x1920 reel: ASCII video on top, code typing below |

## Requirements
- Python 3.9 or newer
- FFmpeg available on PATH (`winget install ffmpeg` on Windows)
- Python packages: `pip install -r requirements.txt`

FFmpeg is a separate program, so it is not listed in `requirements.txt`.

## Usage
```
python ascii_video.py input.mp4 output.mp4
python ascii_video_hd.py input.mp4 output.mp4
python ascii_reel.py input.mp4 reel.mp4 --seconds 27
```

## Options
- `--cols N` (`ascii_video.py`, `ascii_video_hd.py`): characters per row. More gives finer detail and a larger frame. For vertical video with the HD script, use `--cols 180`.
- `--seconds N` (`ascii_reel.py`): reel length. Short clips loop.

## Troubleshooting
- `ModuleNotFoundError`: run `pip install -r requirements.txt`.
- `ffmpeg` not found: install it, then reopen the terminal.
- Cannot open or read video: check the file name and folder.
- Wavy patterns in preview: play full screen at full resolution.
