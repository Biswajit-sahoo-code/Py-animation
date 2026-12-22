```
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Created by: Neutron.py
# Instagram: @neutron.py
# GitHub: github.com/Biswajit-sahoo-code
# Original project – Please credit the creator.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

# Blue butterfly animation (1280x720, 30 fps, 438 frames = 14.6 s)

## Run (Python 3.10+)
    python -m venv .venv
    .venv\Scripts\activate        # Windows   (macOS/Linux: source .venv/bin/activate)
    pip install -r requirements.txt
    python main.py                # writes butterfly.mp4
    python main.py --workers 2    # fewer processes if the laptop gets sluggish
    python main.py --frame 300    # preview one frame as PNG

## 15 s reel
    python main.py --end 450      # 450 frames = 15 s
    python make_reel.py           # writes butterfly_reel_15s.mp4

Keep all the files in one folder.
No GPU needed. Expect roughly 2-6 minutes on a Core i5 (estimate, not measured on one).

## Reference breakdown (frame numbers)
| Frames | Content |
|---|---|
| 0-2 / 3-11 | opening still / title card in the source (black here) |
| 12-60 | diagonal approach, head left, trail to upper right |
| 61-141 | cut: side view, crosses and recedes, jagged bright trail |
| 142-197 | cut: head right, grows toward camera |
| 198-203 | dip to black |
| 204-231 | bokeh explosion, camera push |
| 232-267 | particle butterfly zooms out and solidifies |
| 268-349 | front view, gentle wing motion, dust and bokeh |
| 350-355 | dip to black |
| 356-415 | second explosion and particle reveal |
| 416-437 | finished butterfly, closer framing |

## Smoothness and detail
Wing poses are traced every 4-8 frames in the two large flight shots and temporally smoothed; wings
are motion blurred over three sub-frames. Textures are 512x320 with folds, forked veins and glints.

## How it works
* keyframes.py: wing, antenna and trail positions traced from the reference, spline interpolated.
* wings.py: procedural veined, glittering textures on a bending, rippling triangle mesh.
* particles.py: trail ribbons and dust, ambient bokeh, perspective-projected explosion.
* make_reel.py: vertical reel with ASCII video and typing pseudo code.
* scenes.py: timeline, body, antennae, bloom, soft edges, vignette.

In the flight shots the butterfly is a rigid 3-D model with hinged wings (butterfly3d.py), fitted to the
traced poses with SciPy; the front-facing shots use screen-space meshes.

The source video's code-editor border, captions, watermark and soundtrack are not reproduced.
