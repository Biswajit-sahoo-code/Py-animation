# ASCII Video Converter

Turns a video into a colourful ASCII video and keeps the original audio.

## Files
| File | What it is |
|---|---|
| `ascii_video_hd.py` | The converter (320 characters per row by default) |
| `requirements.txt` | Python packages |
| `portrait_video.mp4` | Sample video 1, landscape (1920x1080) |
| `eye_video.mp4` | Sample video 2, vertical (1080x1920) |

Change the sample names above if your files in the repo are named differently.

## Requirements
- Python 3.9 or newer
- FFmpeg available on PATH (`winget install ffmpeg` on Windows)
- Python packages: `pip install -r requirements.txt`

FFmpeg is a separate program, so it is not listed in `requirements.txt`.

## Usage
```
python ascii_video_hd.py input.mp4 output.mp4
```

## Try the sample videos
1. Download or clone this repo and open a terminal in its folder.
2. Install the packages: `pip install -r requirements.txt`
3. Run one of these:

   Sample video 1 (landscape):
   ```
   python ascii_video_hd.py portrait_video.mp4 portrait_ascii.mp4
   ```
   Sample video 2 (vertical, needs `--cols 180`):
   ```
   python ascii_video_hd.py eye_video.mp4 eye_ascii.mp4 --cols 180
   ```
4. Wait for "Done". The new video is saved in the same folder with the full length and the original audio.

## Options
- `--cols N`: characters per row. More gives finer detail and a larger frame. Use `--cols 180` for vertical video.

## Troubleshooting
- `ModuleNotFoundError`: run `pip install -r requirements.txt`.
- `ffmpeg` not found: install it, then reopen the terminal.
- Cannot open or read video: check the file name and folder.
- Wavy patterns in preview: play full screen at full resolution.
