# I Love You Globe

A single-file Python script that renders the "I wrote 'I love you' 22,000 times… and it became the world" animation as a MP4 (720×852, 30 fps).

A dotted pink globe forms out of drifting dots and words, the camera dives in, and then flies country to country. Each country is covered only with "I love you" in its most spoken languages, written in their own scripts. The video shows only the globe, with the *sentences* and *languages* counters on top.

## The four beats

| # | Mode | What happens |
|---|------|--------------|
| 0 | **land** | Dots and words drift in from space and gather into a dotted globe. The *sentences* and *languages* counters climb. |
| 1 | **words** | The camera dives toward the surface and the dots dissolve into words. |
| 2 | **fly-in** | The camera tilts and glides from country to country. Word frequency follows each language's share of speakers (e.g. India → Hindi, Bengali, Telugu, Marathi, Tamil, Gujarati, Urdu, Kannada…). |
| 3 | **quote** | Pull back to the Asia-facing globe, then a closing quote and a "Comment ♥ for the globe" button. |

## Requirements

- Python 3.8+
- [ffmpeg](https://ffmpeg.org) on your `PATH`
- Python packages: `numpy`, `pillow`, `shapely`

```bash
pip install numpy pillow shapely

# ffmpeg
sudo apt install ffmpeg      # Debian / Ubuntu
brew install ffmpeg          # macOS
```

If `ffmpeg` isn't found, the script will also try `imageio-ffmpeg` (`pip install imageio-ffmpeg`).

**Internet is needed once.** On the first run the script downloads the Noto fonts into `./fonts` and the Natural Earth country borders into `./data`. After that it works offline. Fonts are fetched lazily, so only the scripts you actually use are downloaded.

> **Tip:** Arabic and Indic scripts need Pillow built with `libraqm` to shape correctly. Recent Pillow wheels include it; the script warns you if yours doesn't (`pip install --upgrade pillow`).

## Usage

```bash
# Default tour -> i_love_you_globe.mp4
python i_love_you_globe.py

# Choose your own countries (visited in the order given)
python i_love_you_globe.py --countries USA BRA FRA DEU NGA IND CHN JPN

# Zoom into a single country
python i_love_you_globe.py --countries IND

# Show available country codes and their languages
python i_love_you_globe.py --list

# Quick PNG previews at 3s, 9s and 14s instead of a full render
python i_love_you_globe.py --stills 3 9 14 --out preview
```

The default tour is `USA BRA FRA DEU NGA IND CHN JPN`. Country codes are ISO 3 letter codes, and 20 countries are built in.

## Options

| Flag | Default | Description |
|------|---------|-------------|
| `--countries ISO3 ...` | default tour | Countries to visit, in order |
| `--out NAME` | `i_love_you_globe` | Output name, without extension |
| `--fps N` | `30` | Frames per second |
| `--intro SEC` | `6.0` | Seconds of spinning globe |
| `--dive SEC` | `1.8` | Seconds diving into the surface |
| `--dwell SEC` | `1.8` | Seconds spent on each country |
| `--travel SEC` | `0.9` | Seconds flying between countries |
| `--outro SEC` | `3.0` | Seconds pulling back to the globe |
| `--hold SEC` | `2.5` | Seconds holding the final frame |
| `--stills SEC ...` | | Write PNG previews at these timestamps and exit |
| `--frames A B` | | Render only frames `A` to `B-1` (for chunked rendering) |
| `--list` | | List supported country codes and exit |

Total video length is roughly the sum of the timing options, with the dwell and travel times repeated for each country. The script prints the timeline length before it starts rendering.

## Output

- `<out>.mp4`: H.264 (`libx264`, CRF 18, `yuv420p`, `+faststart`), 720×852
- `<out>_<seconds>s.png`: preview stills, when `--stills` is used

Rendering is done frame by frame in pure Python, so a full video takes a while. Use `--stills` to check a look quickly, and `--frames A B` to split a long render into chunks.

## Troubleshooting

**Text shows as boxes or looks wrong**

- Delete the `./fonts` folder and run again so the fonts download cleanly.
- If you are offline on the first run, the fonts can't download. The script falls back to a system font, but non-Latin text may show as boxes until the fonts are downloaded once.
- Update Pillow: `pip install --upgrade pillow`.

## Adding or editing countries

Each entry in the `COUNTRIES` dictionary defines a country's name, centre (lat, lon), coverage radius `R` in degrees, horizontal label spacing `dx` in km, and a list of languages. Every language is a tuple of:

```python
(language, phrase, font_key, speaker_share_weight)
# e.g. ("Hindi", "...", "deva", 44)
```

The `font_key` must exist in `FONT_FILES` (Latin, Arabic, Devanagari, Bengali, Telugu, Tamil, Kannada, Gujarati, Malayalam, Gurmukhi, and Chinese, Japanese and Korean). The country must also exist in the Natural Earth data, using its ISO 3 code.

## Credits

- Country borders: [Natural Earth](https://www.naturalearthdata.com) (via `nvkelso/natural-earth-vector`)
- Fonts: [Noto](https://github.com/notofonts) by Google
