#!/usr/bin/env python3
"""ChimiChop.gif: an animated tour of real ChimiChop screenshots (not a screen recording).

    python tools/chimichop_gif.py <Chimi-Chop checkout> ChimiChop.gif [--font <ttf or woff2>]

Needs Pillow and ffmpeg.
"""

from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 800, 450, 12
INK, TEAL, PINK, VIOLET, TEXT = (11, 14, 19), (60, 230, 197), (255, 92, 210), (111, 108, 255), (232, 237, 243)


def ease(t: float) -> float:
    return t * t * (3 - 2 * t)


def window(image: Image.Image, box: tuple) -> Image.Image:
    """The part of a screenshot given as (centre x, centre y, width) in fractions, at 16:9."""
    cx, cy, frac = box
    w = image.width * frac
    h = w * H / W
    canvas = Image.new("RGB", (round(w), round(h)), INK)
    left, top = image.width * cx - w / 2, image.height * cy - h / 2
    top = min(max(top, 0), max(image.height - h, 0))
    left = min(max(left, 0), max(image.width - w, 0))
    canvas.paste(image, (round(-left), round(-top)))
    return canvas.resize((W, H), Image.LANCZOS)


def caption(frame: Image.Image, text: str, font, accent) -> Image.Image:
    draw = ImageDraw.Draw(frame)
    width = draw.textlength(text, font=font)
    draw.rectangle([0, H - 62, width + 44, H - 14], fill=INK)
    draw.rectangle([0, H - 62, 8, H - 14], fill=accent)
    draw.text((26, H - 59), text, font=font, fill=TEXT)
    return frame


def title(logo: Image.Image, big, small) -> Image.Image:
    frame = Image.new("RGB", (W, H), INK)
    draw = ImageDraw.Draw(frame)
    for x in range(W):  # a waveform in the app's own colours, not a measurement of anything
        t = x / W
        amp = 8 + 46 * abs(((x * 37) % 101) / 101 - 0.5) * (1 if (x // 40) % 2 else 1.6)
        colour = tuple(round(a + (b - a) * t) for a, b in zip(TEAL, PINK))
        if x % 4 < 2:
            draw.line([x, 378 - amp / 2, x, 378 + amp / 2], fill=colour)
    mark = logo.resize((round(logo.width * 190 / logo.height), 190), Image.LANCZOS)
    frame.paste(mark, (60, 70), mark)
    x = 90 + mark.width
    draw.text((x, 92), "CHIMICHOP", font=big, fill=TEXT)
    for i, line in enumerate(["Slice samples. Shape sounds.", "Build something ridiculous."]):
        draw.text((x + 3, 184 + i * 36), line, font=small, fill=TEAL if i == 0 else PINK)
    return frame


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--font", type=Path, default=Path("C:/Windows/Fonts/bahnschrift.ttf"))
    args = parser.parse_args()

    ui = args.repo / "docs" / "ui"
    shot = lambda p: Image.open(p).convert("RGB")
    main_ui = shot(args.repo / "docs" / "main.png")
    logo = Image.open(args.repo / "site" / "img" / "logo.png").convert("RGBA")
    big = ImageFont.truetype(str(args.font), 80)
    small = ImageFont.truetype(str(args.font), 27)
    label = ImageFont.truetype(str(args.font), 32)

    full = (0.5, 0.5, 1.0)
    # (screenshot, start view, end view, seconds, caption, accent)
    scenes = [
        (main_ui, full, full, 1.4, "Drop in a track: tempo and key found", TEAL),
        (main_ui, full, (0.34, 0.34, 0.55), 1.8, "Chopped at the transients", VIOLET),
        (main_ui, (0.34, 0.34, 0.55), (0.33, 0.79, 0.56), 1.8, "Play the slices from 64 pads", PINK),
        (shot(ui / "after-stems-tab.png"), full, (0.5, 0.66, 0.82), 1.7, "Split into stems on your own computer", TEAL),
        (shot(args.repo / "site" / "img" / "multi.png"), full, (0.5, 0.32, 0.8), 1.7, "Multisampler key map", VIOLET),
    ]

    frames: list[Image.Image] = []
    opening = title(logo, big, small)
    frames += [opening] * round(1.6 * FPS)

    def dissolve(into: Image.Image, count: int = 4) -> None:
        start = frames[-1]
        frames.extend(Image.blend(start, into, (i + 1) / (count + 1)) for i in range(count))

    for image, start, end, seconds, text, accent in scenes:
        count = round(seconds * FPS)
        move = 8  # the camera moves for two thirds of a second, then holds still (which also keeps the file small)
        views = [tuple(a + (b - a) * ease(min(1.0, i / move)) for a, b in zip(start, end)) for i in range(count)]
        rendered = [caption(window(image, view), text, label, accent) for view in views]
        dissolve(rendered[0])
        frames += rendered
    dissolve(opening)

    with tempfile.TemporaryDirectory() as temp:
        for i, frame in enumerate(frames):
            frame.save(Path(temp) / f"{i:04d}.png")
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(Path(temp) / "%04d.png"), "-vf",
             "split[a][b];[a]palettegen=max_colors=160:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle",
             "-loop", "0", str(args.out)], check=True)
    print(f"{args.out.name}: {len(frames) / FPS:.1f} s, {args.out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
