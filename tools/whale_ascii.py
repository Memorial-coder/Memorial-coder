"""Turn the DeepSeek whale mark into a shaded block-character artwork.

The logo is a flat silhouette, so a straight luminance map would be a solid
slab. Instead the interior gets a diagonal light sweep (dense toward the
raised tail, fading toward the belly), which reads as depth.

Usage:
    python tools/whale_ascii.py
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "whale-render.png"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from art_styles import render_svg  # noqa: E402

COLS = 72


def whale_ascii(cols: int = COLS) -> list[str]:
    img = Image.open(SRC).convert("RGB")
    width, height = img.size
    pixels = img.load()
    mask = Image.new("L", (width, height), 0)
    mp = mask.load()
    for y in range(height):
        for x in range(width):
            r, g, b = pixels[x, y]
            if b > 140 and b > r + 30 and g >= r:
                mp[x, y] = 255
    mask = mask.crop(mask.getbbox())
    rows = round(cols * mask.height / mask.width * 1.45)
    small = mask.resize((cols, rows), Image.Resampling.LANCZOS)
    sp = small.load()
    lines = []
    for y in range(rows):
        line = []
        for x in range(cols):
            coverage = sp[x, y]
            if coverage < 110:
                line.append(" ")
                continue
            t = (x / (cols - 1) + (1 - y / (rows - 1))) / 2   # 1 = top right
            line.append("█" if t > 0.72 else "▓" if t > 0.48
                        else "▒" if t > 0.26 else "░")
        lines.append("".join(line))
    return lines


def main() -> None:
    lines = whale_ascii()
    (ROOT / "assets" / "art-style-whale.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    render_svg("whale", lines, 1.45)

    entries = [
        ("A - 干净字符版（降噪 + 柔和字符）", "art-preview-clean.svg"),
        ("B - 线稿版（只画轮廓）", "art-preview-lines.svg"),
        ("C - 方块网点版（猫）", "art-preview-blocks.svg"),
        ("D - DeepSeek 鲸鱼（字符画版）", "art-preview-whale.svg"),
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
