"""Generate alternative ASCII art styles from the avatar, for A/B comparison.

Writes assets/art-style-<name>.txt plus a standalone dark preview SVG for
each style, then compare_art.html showing all of them side by side.

Usage:
    python tools/art_styles.py
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "avatar.jpg"
ADVANCE = 0.5995
PREVIEW_W = 560.0

RAMP_CLEAN = " .:-=+*oO#@"          # soft, friendly glyph set
RAMP_LINES = " .:-=+*#@"            # used for edge strength
RAMP_BLOCKS = " ░▒▓█"               # unicode halftone


def prep(cols: int, cell_aspect: float, *, blur: float = 0.0, median: int = 0) -> Image.Image:
    """Grayscale, resize to the character grid, optionally denoise."""
    with Image.open(SRC) as original:
        image = ImageOps.exif_transpose(original).convert("L")
        image = ImageOps.autocontrast(image, cutoff=0.6)
        if blur:
            image = image.filter(ImageFilter.GaussianBlur(blur))
        rows = max(1, round(cols * image.height / image.width * cell_aspect))
        image = image.resize((cols, rows), Image.Resampling.LANCZOS)
        if median:
            image = image.filter(ImageFilter.MedianFilter(median))
        return image


def suppress_bg(image: Image.Image) -> Image.Image:
    """Zero the uniform backdrop so it maps to blank glyphs."""
    width, height = image.size
    pixels = image.load()
    edge = [pixels[x, 0] for x in range(width)] + [pixels[x, height - 1] for x in range(width)]
    edge += [pixels[0, y] for y in range(height)] + [pixels[width - 1, y] for y in range(height)]
    background = statistics_median(edge)
    if center_mean(image) < background:
        image = ImageOps.invert(image)
        pixels = image.load()
        edge = [pixels[x, 0] for x in range(width)] + [pixels[x, height - 1] for x in range(width)]
        edge += [pixels[0, y] for y in range(height)] + [pixels[width - 1, y] for y in range(height)]
        background = statistics_median(edge)
    span = 255 - background
    if span > 8:
        image = image.point(lambda p: max(0, (p - background) * 255 // span))
    return image


def statistics_median(values: list[int]) -> int:
    values = sorted(values)
    return values[len(values) // 2]


def center_mean(image: Image.Image) -> float:
    width, height = image.size
    pixels = image.load()
    x0, x1, y0, y1 = width // 4, 3 * width // 4, height // 4, 3 * height // 4
    return sum(pixels[x, y] for x in range(x0, x1, 3) for y in range(y0, y1, 3)) / (
        len(range(x0, x1, 3)) * len(range(y0, y1, 3))
    )


def ramp_map(image: Image.Image, ramp: str, gamma: float, bg_cut: int) -> list[str]:
    last = len(ramp) - 1
    return [
        "".join(" " if p < bg_cut else ramp[min(last, int((p / 255) ** gamma * last))]
                for p in [image.getpixel((x, y)) for x in range(image.width)])
        for y in range(image.height)
    ]


def block_map(image: Image.Image) -> list[str]:
    return [
        "".join(RAMP_BLOCKS[min(3, p * 4 // 256)]
                for p in [image.getpixel((x, y)) for x in range(image.width)])
        for y in range(image.height)
    ]


def style_clean() -> tuple[str, list[str], float]:
    img = suppress_bg(prep(88, 0.52, blur=1.2, median=3))
    return "clean", ramp_map(img, RAMP_CLEAN, gamma=1.15, bg_cut=26), 0.52


def style_lines() -> tuple[str, list[str], float]:
    img = prep(88, 0.52, blur=1.6).filter(ImageFilter.FIND_EDGES)
    img = img.point(lambda p: min(255, p * 2))
    return "lines", ramp_map(img, RAMP_LINES, gamma=0.85, bg_cut=46), 0.52


def style_blocks() -> tuple[str, list[str], float]:
    img = suppress_bg(prep(40, 1.45, blur=1.4, median=3))
    return "blocks", block_map(img), 1.45


def render_svg(name: str, lines: list[str], cell_aspect: float) -> Path:
    cols = max(len(line) for line in lines)
    font = PREVIEW_W / (cols * ADVANCE)
    line_h = font * ADVANCE / cell_aspect
    height = round((len(lines) - 1) * line_h + font * 1.4)
    tspans = "\n".join(
        f'<tspan x="16" y="{font * 1.1 + i * line_h:.2f}">{line}</tspan>'
        for i, line in enumerate(lines)
    )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{PREVIEW_W + 32:.0f}" height="{height}" '
        f'font-family="Consolas,Menlo,monospace" font-size="{font:.2f}">'
        f'<rect width="100%" height="100%" fill="#0d1117" rx="12"/>'
        f'<text fill="#c9d1d9" xml:space="preserve">{tspans}</text></svg>'
    )
    out = ROOT / "assets" / f"art-preview-{name}.svg"
    out.write_text(svg, encoding="utf-8")
    print(f"wrote {out.name} ({cols} cols x {len(lines)} rows)")
    return out


def main() -> None:
    svgs = []
    for maker in (style_clean, style_lines, style_blocks):
        name, lines, aspect = maker()
        (ROOT / "assets" / f"art-style-{name}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        svgs.append((name, render_svg(name, lines, aspect)))
    items = "\n".join(
        f'<h2>{label}</h2><img src="assets/{path.name}" width="620">'
        for label, (_, path) in zip(
            ("A - 干净字符版（降噪 + 柔和字符）", "B - 线稿版（只画轮廓）", "C - 方块网点版（Unicode 色块）"),
            svgs,
        )
    )
    html = (
        '<!doctype html><meta charset="utf-8">'
        "<style>body{margin:24px;background:#0d1117;color:#c9d1d9;font-family:Consolas,monospace}"
        "img{display:block}h2{font-size:15px;color:#f76e0a;margin:18px 0 6px}</style>"
        f"{items}"
    )
    (ROOT / "compare_art.html").write_text(html, encoding="utf-8")
    print("wrote compare_art.html")


if __name__ == "__main__":
    main()
