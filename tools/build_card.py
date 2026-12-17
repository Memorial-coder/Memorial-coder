"""Build dark_mode.svg and light_mode.svg from local profile data.

Requires Python 3.10+ only. Generate the ASCII files first with:
    python tools/image_to_ascii.py
Then run:
    python tools/build_card.py
"""

from __future__ import annotations

import html
import json
import random
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PROFILE_SRC = ROOT / "profile.json"
STATS_SRC = ROOT / "cache" / "stats.json"

# Consolas normally advances 0.55em. size-adjust:109% below makes its advance
# match the generic 0.60em monospace fallback to avoid cross-platform drift.
ADVANCE = 0.5995
# Shared width: card, link row, contribution board.
# build_links needs (CANVAS_W - 2*GAP)/3 to be a whole multiple of PX=3,
# i.e. (CANVAS_W - 28) divisible by 9. 1018 satisfies this (990/9=110).
CANVAS_W = 1018
ART_COL_WIDTH = 414.0
ART_CELL_ASPECT = 0.52
PANEL_FONT = 16.0
PANEL_LINE = 20.0
PANEL_COLS = 58
MARGIN = 16
GUTTER = 20
LINE_MID = 0.35
LINE_PAD = 0.65

THEMES = {
    "dark": {
        "art_src": ROOT / "assets" / "ascii-art.txt",
        "art_prefix": "ascii-art",
        "bg": "#0d1117", "fg": "#c9d1d9", "art": "#c9d1d9",
        "key": "#f76e0a", "value": "#a5d6ff", "dots": "#616e7f",
        "add": "#3fb950", "delete": "#f85149", "border": "#30363d",
    },
    "light": {
        "art_src": ROOT / "assets" / "ascii-art-light.txt",
        "art_prefix": "ascii-art-light",
        "bg": "#ffffff", "fg": "#24292f", "art": "#24292f",
        "key": "#bc4c00", "value": "#0550ae", "dots": "#8c959f",
        "add": "#1a7f37", "delete": "#cf222e", "border": "#d0d7de",
    },
}

# --- Matrix logos -----------------------------------------------------------
# profile.json sets "art": "logo-matrix" with a "logos" list. Each logo is
# drawn as flickering random characters in its brand colour for a while, then
# the next one takes over. All frames are precomputed here (SMIL cannot
# randomise) and cycled with discrete visibility switches on one master clock.
MATRIX_COLS = 56
MATRIX_ROWS = 30
MATRIX_POOL = "@#$%&*+=<>/\\|01?^~:-."
MATRIX_FLICKER = 0.11        # s per random frame
MATRIX_FRAMES_PER = 16       # frames per logo before the next takes over
MATRIX_NOISE_FRAMES = 3      # full-rect static between two logos
LOGO_COLORS = {
    "whale": {"dark": "#6E97FF", "light": "#4D6BFE"},
    "openai": {"dark": "#ffffff", "light": "#24292f"},
    "claude": {"dark": "#D97757", "light": "#C15F3C"},
}

# The Gemini spark gets Google's four brand colours, one per quadrant,
# meeting at the centre of the star.
GEMINI_QUADS = {"up": "#4285F4", "right": "#EA4335", "down": "#FBBC05", "left": "#34A853"}


def gemini_color(i: int, j: int, cols: int, rows: int) -> str:
    dx = i - (cols - 1) / 2
    dy = j - (rows - 1) / 2
    if abs(dx) >= abs(dy):
        return GEMINI_QUADS["right" if dx > 0 else "left"]
    return GEMINI_QUADS["up" if dy < 0 else "down"]


def color_fn_for(name: str, theme_name: str):
    if name == "googlegemini":
        return lambda i, j: gemini_color(i, j, MATRIX_COLS, MATRIX_ROWS)
    base = LOGO_COLORS.get(name, {}).get(theme_name, "#c9d1d9")
    return lambda i, j: base


# One hop shared by every frame: all frame groups begin at t=0, so the phase
# stays in lock-step no matter which frame is visible.
BOUNCE = ('<animateTransform attributeName="transform" type="translate" '
          'values="0,0;0,-4;0,0" keyTimes="0;0.4;1" calcMode="spline" '
          'keySplines="0.3 0 0.2 1;0.6 0 0.4 1" dur="0.66s" repeatCount="indefinite"/>')


def logo_cells(png: str, cols: int, rows: int) -> list[list[bool]]:
    """Boolean grid of a glyph bitmap, aspect-preserved and centred."""
    with Image.open(ROOT / "assets" / png) as img:
        gray = img.convert("L")
    mask = gray.point(lambda p: 255 if p < 200 else 0)
    bbox = mask.getbbox()
    if not bbox:
        raise SystemExit(f"{png}: glyph not found (blank render?)")
    mask = mask.crop(bbox)
    aspect = mask.height / mask.width
    gw = cols
    gh = round(gw * aspect * 0.52)
    if gh > rows:
        gh = rows
        gw = max(1, min(cols, round(gh / (aspect * 0.52))))
    small = mask.resize((gw, gh), Image.Resampling.LANCZOS)
    sp = small.load()
    canvas = [[False] * cols for _ in range(rows)]
    x_off = (cols - gw) // 2
    y_off = (rows - gh) // 2
    for j in range(gh):
        for i in range(gw):
            if sp[i, j] >= 110:
                canvas[y_off + j][x_off + i] = True
    return canvas


def whale_grid(cols: int) -> list[list[bool]]:
    """Boolean cell grid of the whale silhouette at the art resolution."""
    with Image.open(ROOT / "assets" / "whale-render.png") as img:
        rgb = img.convert("RGB")
    width, height = rgb.size
    pixels = rgb.load()
    mask = Image.new("L", (width, height), 0)
    mp = mask.load()
    for y in range(height):
        for x in range(width):
            r, g, b = pixels[x, y]
            if b > 140 and b > r + 30 and g >= r:
                mp[x, y] = 255
    mask = mask.crop(mask.getbbox())
    rows = round(cols * mask.height / mask.width * 0.52)
    small = mask.resize((cols, rows), Image.Resampling.LANCZOS)
    sp = small.load()
    return [[sp[x, y] >= 110 for x in range(cols)] for y in range(rows)]


def visibility_anim(windows: list[tuple[float, float]], period: float) -> tuple[str, str]:
    """Initial visibility + a discrete SMIL switch for the given windows."""
    initial = "visible" if windows[0][0] == 0.0 else "hidden"
    values = [initial]
    times = [0.0]
    for start, end in windows:
        if start > 0:
            values.append("visible")
            times.append(start)
        if end < period:
            values.append("hidden")
            times.append(end)
    key_times = ";".join(f"{t / period:.5f}" for t in times)
    anim = (f'<animate attributeName="visibility" values="{";".join(values)}" '
            f'keyTimes="{key_times}" dur="{period:g}s" calcMode="discrete" '
            f'repeatCount="indefinite"/>')
    return initial, anim


def matrix_text(cell_rows: list[list[tuple[str, str]]], font: float, y0: float,
                line_h: float, windows: list[tuple[float, float]], period: float) -> str:
    row_spans = []
    for j, cells in enumerate(cell_rows):
        runs: list[list[str]] = []
        for ch, color in cells:
            if runs and runs[-1][1] == color:
                runs[-1][0] += ch
            else:
                runs.append([ch, color])
        while runs and runs[-1][0].endswith(" "):
            runs[-1][0] = runs[-1][0][:-1]
        spans = "".join(f'<tspan fill="{color}">{esc(text)}</tspan>' for text, color in runs)
        row_spans.append(f'<tspan x="{MARGIN}" y="{y0 + j * line_h:.2f}">{spans}</tspan>')
    initial, anim = visibility_anim(windows, period)
    return (f'<g>{BOUNCE}<text font-size="{font:.2f}px" class="ascii" '
            f'visibility="{initial}">{anim}\n{chr(10).join(row_spans)}\n</text></g>')


def build_logo_matrix_art(theme_name: str, logos: list[str], font: float,
                          y0: float, line_h: float) -> str:
    """Per logo: flicker frames, then full-rect static that thickens frame by
    frame and dissolves into the next logo's shape."""
    parts = []
    dots = THEMES[theme_name]["dots"]
    seg_frames = MATRIX_FRAMES_PER + MATRIX_NOISE_FRAMES
    total_frames = seg_frames * len(logos)
    period = total_frames * MATRIX_FLICKER
    tick = 0
    for k, name in enumerate(logos):
        png = "whale-render.png" if name == "whale" else f"icon-{name}-render.png"
        grid = logo_cells(png, MATRIX_COLS, MATRIX_ROWS)
        color_fn = color_fn_for(name, theme_name)
        for _ in range(MATRIX_FRAMES_PER):
            index = tick % seg_frames
            frame_rng = random.Random(f"{name}:{index}")
            start = tick * MATRIX_FLICKER
            tick += 1
            end = period if tick == total_frames else start + MATRIX_FLICKER
            cell_rows = [[(frame_rng.choice(MATRIX_POOL) if cell else " ", color_fn(i, j))
                          for i, cell in enumerate(row)] for j, row in enumerate(grid)]
            parts.append(matrix_text(cell_rows, font, y0, line_h, [(start, end)], period))
        for n in range(MATRIX_NOISE_FRAMES):
            rng = random.Random(f"static:{k}:{n}")
            density = 0.45 + 0.2 * n
            cell_rows = [[(rng.choice(MATRIX_POOL) if rng.random() < density else " ", dots)
                          for _ in range(MATRIX_COLS)] for _ in range(MATRIX_ROWS)]
            start = tick * MATRIX_FLICKER
            tick += 1
            end = period if tick == total_frames else start + MATRIX_FLICKER
            parts.append(matrix_text(cell_rows, font, y0, line_h, [(start, end)], period))
    return "\n".join(parts)


def esc(text: object) -> str:
    return html.escape(str(text), quote=False)


class Row:
    """Build one fixed-width panel row with elastic dot leaders."""

    def __init__(self) -> None:
        self.segments: list[dict] = []

    def text(self, value: object, cls: str | None = None) -> "Row":
        self.segments.append({"kind": "text", "value": str(value), "class": cls})
        return self

    def key(self, value: str) -> "Row":
        for index, part in enumerate(value.split(".")):
            if index:
                self.text(".")
            self.text(part, "key")
        return self

    def value(self, value: object) -> "Row":
        return self.text(value, "value")

    def fill(self, char: str = ".") -> "Row":
        self.segments.append({"kind": "fill", "char": char})
        return self

    def fill_widths(self, width: int) -> list[int]:
        fixed = sum(len(s["value"]) for s in self.segments if s["kind"] == "text")
        fills = [s for s in self.segments if s["kind"] == "fill"]
        slack = width - fixed
        if slack < len(fills):
            plain = "".join(s.get("value", "~") for s in self.segments)
            raise ValueError(f"Row needs more than {width} columns: {plain!r}")
        base, extra = divmod(slack, len(fills))
        return [base + (1 if i < extra else 0) for i in range(len(fills))]

    def render(self, x: float, y: float, width: int) -> str:
        fill_widths = self.fill_widths(width)
        fill_index = 0
        total = 0
        output = []
        for segment in self.segments:
            if segment["kind"] == "fill":
                body = segment["char"] * fill_widths[fill_index]
                fill_index += 1
                cls = "cc"
            else:
                body = segment["value"]
                cls = segment["class"]
            total += len(body)
            if cls:
                output.append(f'<tspan class="{cls}">{esc(body)}</tspan>')
            else:
                output.append(esc(body))
        assert total == width, f"Expected {width} columns, rendered {total}"
        return f'<tspan x="{x:g}" y="{y:g}">{"".join(output)}</tspan>'


def info_row(key: str, value: object) -> Row:
    return (
        Row().text(". ", "cc").key(key).text(":").text(" ", "cc")
        .fill().text(" ", "cc").value(value)
    )


def rule_row(label: str, bold: bool = False) -> Row:
    row = Row().text(label, "title" if bold else None)
    return row.text(" -").fill("—").text("-")


def load_art(path: Path) -> list[str]:
    if not path.exists():
        raise SystemExit(f"Missing {path}. Run tools/image_to_ascii.py first.")
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines:
        raise SystemExit(f"No ASCII art in {path}")
    filled = [i for i, line in enumerate(lines) if line.strip()]
    if not filled:
        raise SystemExit(f"No ASCII art in {path}")
    lines = lines[filled[0]:filled[-1] + 1]
    width = max(len(line) for line in lines)
    return [line.ljust(width) for line in lines]


def load_stats() -> dict[str, str]:
    fields = ("repos", "contrib", "stars", "commits", "followers", "loc", "added", "deleted")
    blank = {key: "--" for key in fields}
    if not STATS_SRC.exists():
        return blank
    raw = json.loads(STATS_SRC.read_text(encoding="utf-8"))
    return {
        key: f"{raw[key]:,}" if isinstance(raw.get(key), int) else blank[key]
        for key in fields
    }


def art_metrics(columns: int) -> tuple[float, float]:
    font_size = ART_COL_WIDTH / (columns * ADVANCE)
    return font_size, font_size * ADVANCE / ART_CELL_ASPECT


# --- Animated portrait ------------------------------------------------------
# A clean frame holds, then three glitch frames flicker by and resolve back
# to the portrait. All frames share one master clock; SMIL discrete visibility
# switches are the only animation GitHub's <img> pipeline allows here.
# Windows in seconds on the master clock:
#   clean [0, 2.6)  g1 [2.6, 2.7)  g2 [2.7, 2.8)  g3 [2.8, 2.92)
#   g2 again [2.92, 3.02)  g1 again [3.02, 3.12)  -> loop back to clean
ART_PERIOD = 3.12
ART_WINDOWS = {
    0: [(0.0, 2.6)],                    # clean
    1: [(2.6, 2.7), (3.02, ART_PERIOD)],
    2: [(2.7, 2.8), (2.92, 3.02)],
    3: [(2.8, 2.92)],
}


def art_text(lines: list[str], fill: str, font: float, y0: float, line_height: float,
            frame_index: int | None = None) -> str:
    """One <text> element; with frame_index, SMIL visibility for that frame."""
    tspans = "\n".join(
        f'<tspan x="{MARGIN}" y="{y0 + i * line_height:.2f}">{esc(line)}</tspan>'
        for i, line in enumerate(lines)
    )
    if frame_index is None:
        return f'<text fill="{fill}" font-size="{font:.2f}px" class="ascii">\n{tspans}\n</text>'

    windows = ART_WINDOWS[frame_index]
    values, times = [], [0.0]
    visible_at_zero = windows[0][0] == 0.0
    values.append("visible" if visible_at_zero else "hidden")
    for start, end in windows:
        if start > 0:
            values.append("visible")
            times.append(start)
        if end < ART_PERIOD:
            values.append("hidden")
            times.append(end)
    key_times = ";".join(f"{t / ART_PERIOD:.5f}" for t in times)
    initial = "visible" if visible_at_zero else "hidden"
    anim = (f'<animate attributeName="visibility" values="{";".join(values)}" '
            f'keyTimes="{key_times}" dur="{ART_PERIOD:g}s" calcMode="discrete" '
            f'repeatCount="indefinite"/>')
    return (f'<text fill="{fill}" font-size="{font:.2f}px" class="ascii" '
            f'visibility="{initial}">{anim}\n{tspans}\n</text>')


def build_art(theme: dict, art: list[str], font: float, y0: float, line_height: float) -> str:
    """Static portrait, or clean + glitch frames when those assets exist."""
    frames = []
    for index in (1, 2, 3):
        path = ROOT / "assets" / f"{theme['art_prefix']}-glitch-{index}.txt"
        if not path.exists():
            return art_text(art, theme["art"], font, y0, line_height)
        frames.append(load_art(path))
    elements = [art_text(art, theme["art"], font, y0, line_height, frame_index=0)]
    elements += [
        art_text(frame, theme["art"], font, y0, line_height, frame_index=index)
        for index, frame in zip((1, 2, 3), frames)
    ]
    return "\n".join(elements)


def build_panel(profile: dict, x: float, y0: float) -> tuple[list[str], int]:
    stats = load_stats()
    rows: list[Row | None] = [rule_row(profile["title"], bold=True)]
    for item in profile["info"]:
        rows.append(None if item is None else info_row(item[0], item[1]))
    rows.extend([None, rule_row("- Contact")])
    rows.extend(info_row(key, value) for key, value in profile["contact"])
    rows.extend([None, rule_row("- GitHub Stats")])

    rows.append(
        Row().text(". ", "cc").key("Repos").text(":").text(" ", "cc").fill()
        .text(" ", "cc").value(stats["repos"]).text(" {")
        .text("Contributed", "key").text(": ").value(stats["contrib"])
        .text("} | ").key("Stars").text(":").text(" ", "cc").fill()
        .text(" ", "cc").value(stats["stars"])
    )
    rows.append(
        Row().text(". ", "cc").key("Commits").text(":").text(" ", "cc").fill()
        .text(" ", "cc").value(stats["commits"]).text(" | ")
        .key("Followers").text(":").text(" ", "cc").fill()
        .text(" ", "cc").value(stats["followers"])
    )
    rows.append(
        Row().text(". ", "cc").key("Lines of Code").text(":").text(" ", "cc")
        .fill().text(" ", "cc").value(stats["loc"]).text(" ( ")
        .text(stats["added"], "addColor").text("++", "addColor").text(", ")
        .text(stats["deleted"], "delColor").text("--", "delColor").text(" )")
    )

    output = []
    for index, row in enumerate(rows):
        y = y0 + index * PANEL_LINE
        output.append(f'<tspan x="{x:g}" y="{y:g}" class="cc">.</tspan>' if row is None
                      else row.render(x, y, PANEL_COLS))

    cursor_y = y0 + (len(rows) + 1) * PANEL_LINE
    output.append(
        f'<tspan x="{x:g}" y="{cursor_y:g}"><tspan class="key">&gt; </tspan>'
        '<tspan class="value">█<animate attributeName="opacity" values="1;0" '
        'dur="1.06s" calcMode="discrete" repeatCount="indefinite"/></tspan></tspan>'
    )
    return output, len(rows) + 2


def build(theme_name: str, profile: dict) -> str:
    theme = THEMES[theme_name]
    matrix_mode = profile.get("art") == "logo-matrix"
    logos = profile.get("logos", ["whale"])
    if matrix_mode:
        art_rows, art_cols = MATRIX_ROWS, MATRIX_COLS
    else:
        art = load_art(theme["art_src"])
        art_rows, art_cols = len(art), max(len(line) for line in art)
    art_font, art_line = art_metrics(art_cols)
    panel_x = MARGIN + ART_COL_WIDTH + GUTTER

    _, panel_rows = build_panel(profile, panel_x, 0)
    panel_span = (panel_rows - 1) * PANEL_LINE
    art_span = (art_rows - 1) * art_line
    half = max(panel_span / 2 + LINE_PAD * PANEL_FONT,
               art_span / 2 + LINE_PAD * art_font)
    axis = MARGIN + half
    panel_lines, _ = build_panel(profile, panel_x,
                                 axis - panel_span / 2 + LINE_MID * PANEL_FONT)
    art_y0 = axis - art_span / 2 + LINE_MID * art_font
    width = CANVAS_W
    height = round(2 * axis)

    if matrix_mode:
        art_svg = build_logo_matrix_art(theme_name, logos, art_font, art_y0, art_line)
    else:
        art_svg = build_art(theme, art, art_font, art_y0, art_line)

    return f"""<?xml version='1.0' encoding='UTF-8'?>
<svg xmlns="http://www.w3.org/2000/svg" width="{width}px" height="{height}px"
     viewBox="0 0 {width} {height}" role="img" aria-label="{esc(profile['title'])} profile card"
     font-family="ConsolasFallback,Consolas,Menlo,monospace">
<style>
@font-face {{
  src: local('Consolas'), local('Consolas Bold');
  font-family: 'ConsolasFallback';
  font-display: swap;
  size-adjust: 109%;
}}
.key {{fill: {theme['key']};}}
.value {{fill: {theme['value']};}}
.title {{fill: {theme['key']}; font-weight: bold;}}
.addColor {{fill: {theme['add']};}}
.delColor {{fill: {theme['delete']};}}
.cc {{fill: {theme['dots']};}}
text, tspan {{white-space: pre;}}
</style>
<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="15"
      fill="{theme['bg']}" stroke="{theme['border']}"/>
{art_svg}
<text fill="{theme['fg']}" font-size="{PANEL_FONT:g}px">
{chr(10).join(panel_lines)}
</text>
</svg>
"""


def main() -> None:
    profile = json.loads(PROFILE_SRC.read_text(encoding="utf-8"))
    for theme in THEMES:
        output = ROOT / f"{theme}_mode.svg"
        output.write_text(build(theme, profile), encoding="utf-8")
        print(f"wrote {output.name} ({output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
