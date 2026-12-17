"""Convert assets/avatar.jpg into theme-specific ASCII art.

Run from anywhere with Python 3.10+ and Pillow installed:
    python tools/image_to_ascii.py

The dark card uses light glyphs, so bright source pixels get dense glyphs.
The light card uses dark glyphs, so dark source pixels get dense glyphs.
"""

from __future__ import annotations

import argparse
import random
import statistics
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCE = ROOT / "assets" / "avatar.jpg"
DEFAULT_DARK_OUT = ROOT / "assets" / "ascii-art.txt"
DEFAULT_LIGHT_OUT = ROOT / "assets" / "ascii-art-light.txt"

# Runs from the least visible glyph to the most visible glyph.
DARK_RAMP = " .,:;'`^~-+=*!?%#$@"


def convert(source: Path, columns: int, cell_aspect: float, gamma: float,
            bg_cut: int = 26) -> list[str]:
    """Return a rectangular character grid without stripping spaces."""
    with Image.open(source) as original:
        image = ImageOps.exif_transpose(original).convert("L")
        image = ImageOps.autocontrast(image, cutoff=0.6)
        image = ImageEnhance.Contrast(image).enhance(1.08)
        rows = max(1, round(columns * image.height / image.width * cell_aspect))
        image = image.resize((columns, rows), Image.Resampling.LANCZOS)

        # Portraits usually sit on a uniform backdrop: take the border median
        # as the background tone, keep whichever polarity puts the subject on
        # top of it, then rescale so the backdrop lands on the blank glyph.
        background = border_median(image)
        if center_mean(image) < background:
            image = ImageOps.invert(image)
            background = border_median(image)
        span = 255 - background
        if span > 8:
            image = image.point(lambda p: max(0, (p - background) * 255 // span))

        last = len(DARK_RAMP) - 1
        return [
            "".join(" " if pixel < bg_cut else DARK_RAMP[int((pixel / 255) ** gamma * last)]
                    for pixel in
                    [image.getpixel((x, y)) for x in range(columns)])
            for y in range(rows)
        ]


def invert(lines: list[str]) -> list[str]:
    """Reverse glyph density while keeping the grid geometry unchanged."""
    table = str.maketrans({c: DARK_RAMP[-1 - i] for i, c in enumerate(DARK_RAMP)})
    return [line.translate(table) for line in lines]


def trim_blank(lines: list[str]) -> list[str]:
    """Drop fully blank rows so inversion cannot resurrect them as solid blocks."""
    filled = [i for i, line in enumerate(lines) if line.strip()]
    return lines[filled[0]:filled[-1] + 1] if filled else lines


def border_median(image: Image.Image) -> float:
    width, height = image.size
    pixels = image.load()
    edge = [pixels[x, 0] for x in range(width)]
    edge += [pixels[x, height - 1] for x in range(width)]
    edge += [pixels[0, y] for y in range(height)]
    edge += [pixels[width - 1, y] for y in range(height)]
    return statistics.median(edge)


def center_mean(image: Image.Image) -> float:
    width, height = image.size
    pixels = image.load()
    x0, x1 = width // 4, 3 * width // 4
    y0, y1 = height // 4, 3 * height // 4
    return statistics.mean(
        pixels[x, y] for x in range(x0, x1, 4) for y in range(y0, y1, 4)
    )


def save(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)} ({len(lines[0])} cols x {len(lines)} rows)")


# Glitch frames swap a share of the visible glyphs for random ASCII noise.
# The noise pool stays inside DARK_RAMP so invert() still works for the light
# theme, and blank backdrop cells are never touched, keeping the silhouette.
NOISE_POOL = "@%$#?!=+*^~-;:"
GLITCH_RATIOS = (0.35, 0.55, 0.75)


def glitch(lines: list[str], ratio: float, seed: int) -> list[str]:
    rng = random.Random(seed)
    out = []
    for line in lines:
        chars = []
        for ch in line:
            if ch != " " and rng.random() < ratio:
                chars.append(rng.choice(NOISE_POOL))
            else:
                chars.append(ch)
        out.append("".join(chars))
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--columns", type=int, default=84)
    parser.add_argument("--cell-aspect", type=float, default=0.52)
    parser.add_argument("--gamma", type=float, default=1.1,
                        help=">1 darkens midtones (quieter background), <1 brightens")
    parser.add_argument("--bg-cut", type=int, default=26,
                        help="Pixels below this remapped brightness become blank (0-80)")
    args = parser.parse_args()

    if not 24 <= args.columns <= 160:
        raise SystemExit("--columns must be between 24 and 160")
    if not 0.35 <= args.cell_aspect <= 0.75:
        raise SystemExit("--cell-aspect must be between 0.35 and 0.75")

    dark = convert(args.source, args.columns, args.cell_aspect, args.gamma)
    dark = trim_blank(dark)
    save(DEFAULT_DARK_OUT, dark)
    save(DEFAULT_LIGHT_OUT, invert(dark))

    for index, ratio in enumerate(GLITCH_RATIOS, start=1):
        frame = glitch(dark, ratio, seed=20261217 + index)
        save(ROOT / "assets" / f"ascii-art-glitch-{index}.txt", frame)
        save(ROOT / "assets" / f"ascii-art-light-glitch-{index}.txt", invert(frame))


if __name__ == "__main__":
    main()
