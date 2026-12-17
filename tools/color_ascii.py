"""Color ASCII preview of the avatar: char by luminance, color by pixel.

Writes assets/art-preview-color-cat.svg and rebuilds compare_art.html with
all five options (A-E).

Usage:
    python tools/color_ascii.py
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "avatar.jpg"
ADVANCE = 0.5995
PREVIEW_W = 620.0
COLS = 60
CELL_ASPECT = 0.52
RAMP = " .:-=+*oO#@"


def build_lines() -> tuple[list[list[tuple[str, str]]], float, float]:
    """Per-cell (char, #rrggbb) rows plus the font metrics used to render."""
    with Image.open(SRC) as original:
        image = ImageOps.exif_transpose(original).convert("RGB")
        image = ImageOps.autocontrast(image, cutoff=0.6)
        image = image.filter(ImageFilter.GaussianBlur(1.0))
        rows = round(COLS * image.height / image.width * CELL_ASPECT)
        small = image.resize((COLS, rows), Image.Resampling.LANCZOS)

    gray = ImageEnhance.Contrast(small.convert("L")).enhance(1.12)
    palette = small.quantize(colors=24, method=Image.Quantize.MEDIANCUT).convert("RGB")

    # Background reference: median of the border cells. Cells whose quantized
    # color stays close to it are backdrop, not subject, and must stay blank
    # even when their luminance slips past the cut.
    sp = small.load()
    edge = [sp[x, 0] for x in range(COLS)] + [sp[x, rows - 1] for x in range(COLS)]
    edge += [sp[0, y] for y in range(rows)] + [sp[COLS - 1, y] for y in range(rows)]
    bg = tuple(sorted(c[i] for c in edge)[len(edge) // 2] for i in range(3))

    gp, pp = gray.load(), palette.load()
    grid = []
    for y in range(rows):
        row = []
        for x in range(COLS):
            lum = gp[x, y]
            ch = RAMP[min(len(RAMP) - 1, int(lum / 255 * (len(RAMP) - 1)))]
            if ch == " ":
                continue
            r, g, b = pp[x, y]
            if lum < 34 or (r - bg[0]) ** 2 + (g - bg[1]) ** 2 + (b - bg[2]) ** 2 < 3600:
                continue
            row.append((ch, f"#{r:02x}{g:02x}{b:02x}"))
        grid.append(row)

    font = PREVIEW_W / (COLS * ADVANCE)
    line_h = font * ADVANCE / CELL_ASPECT
    return grid, font, line_h


def render_svg(grid: list[list[tuple[str, str]]], font: float, line_h: float) -> Path:
    height = round((len(grid) - 1) * line_h + font * 1.4)
    y0 = font * 1.1
    parts = []
    for i, row in enumerate(grid):
        runs: list[tuple[str, str]] = []
        for ch, color in row:
            if runs and runs[-1][1] == color and runs[-1][0][-1] != " ":
                runs[-1] = (runs[-1][0] + ch, color)
            else:
                runs.append((ch, color))
        spans = "".join(f'<tspan fill="{color}">{ch}</tspan>' for ch, color in runs)
        first_x = f' x="{16}"' if True else ""
        parts.append(f'<tspan{first_x} y="{y0 + i * line_h:.2f}">{spans}</tspan>')
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{PREVIEW_W + 32:.0f}" height="{height}" '
        f'font-family="Consolas,Menlo,monospace" font-size="{font:.2f}">'
        f'<rect width="100%" height="100%" fill="#0d1117" rx="12"/>'
        f'<text xml:space="preserve">{"".join(parts)}</text></svg>'
    )
    out = ROOT / "assets" / "art-preview-color-cat.svg"
    out.write_text(svg, encoding="utf-8")
    print(f"wrote {out.name} ({out.stat().st_size:,} bytes)")
    return out


def main() -> None:
    grid, font, line_h = build_lines()
    render_svg(grid, font, line_h)
    entries = [
        ("A - 干净字符版（猫）", "art-preview-clean.svg"),
        ("C - 方块网点版（猫）", "art-preview-blocks.svg"),
        ("D - DeepSeek 鲸鱼（渐变静态）", "art-preview-whale.svg"),
        ("E - 彩色字符版（猫）", "art-preview-color-cat.svg"),
    ]
    items = "\n".join(
        f'<h2>{label}</h2><img src="assets/{src}" width="620">' for label, src in entries
    )
    html = (
        '<!doctype html><meta charset="utf-8">'
        "<style>body{margin:24px;background:#0d1117;color:#c9d1d9;font-family:Consolas,monospace}"
        "img{display:block}h2{font-size:15px;color:#f76e0a;margin:18px 0 6px}</style>"
        f"{items}"
    )
    (ROOT / "compare_art.html").write_text(html, encoding="utf-8")
    print("wrote compare_art.html (4 options)")


if __name__ == "__main__":
    main()
