# Sorry Glass Heart

A shattered ruby glass heart, covered in apologies, heals with gold while pseudocode types itself in a VS Code-style window. One Python script renders the whole video.

**Output:** `sorry_glass_heart.mp4`, 24 seconds, 1080 × 1920, 30 FPS, with sound.

## Features

- 3D glass heart that breaks apart and reassembles
- Kintsugi-style gold seams
- Apologies in 29 languages, wrapped on the glass
- Close-up on Indian scripts
- Self-typing pseudocode window
- Generated heartbeat soundtrack

## Requirements

- Windows 10 or 11
- 64-bit Python 3.10 or newer
- Graphics driver with OpenGL 3.3 or newer
- Internet connection for installing packages and the first run (font download)

## Install

```
py -m pip install numpy pillow opencv-python moderngl uharfbuzz freetype-py imageio-ffmpeg
```

## Run

```
py sorry_glass_heart.py
```

To preview single frames first (here at 3 s and 17 s):

```
py sorry_glass_heart.py still 3 17
```

Building the heart takes a few minutes before the first frame appears. Total render time depends on your computer.

## Customise

| To change | Edit in the script |
|---|---|
| Video title | `'Sorry Glass Heart'` |
| Captions | the list inside `compose()` |
| Pseudocode | `CODE` |
| Apology phrases | `PH` |

A new language may also need its own font added to `VER`.

## Troubleshooting

- **`py` is not recognised:** install Python from python.org, then reopen VS Code.
- **OpenGL or context error:** update your graphics driver. Remote desktops and virtual machines may not provide OpenGL 3.3.
- **Font download fails:** check your connection and run the script again.

## Note

The script was tested on Linux (still frames and a short video export). It has not yet been tested on Windows.

The window in the video shows pseudocode for effect. It is not runnable code.

## Credits

Created by **Neutron.py**

- Instagram: [@neutron.py](https://instagram.com/neutron.py)
- GitHub: [Biswajit-sahoo-code](https://github.com/Biswajit-sahoo-code)

Original project. Please credit the creator.
