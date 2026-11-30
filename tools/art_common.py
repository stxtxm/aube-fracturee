"""Helpers de dessin pixel-art (palette, ombrage, tracés, tampons)."""

from PIL import Image, ImageDraw
import math
import random


def rgba(hex_color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


def lerp_color(c1: tuple[int, int, int, int], c2: tuple[int, int, int, int], t: float) -> tuple[int, int, int, int]:
    t = max(0.0, min(1.0, t))
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(4))


def put_px(img: Image.Image, x: int, y: int, col: tuple[int, int, int, int]) -> None:
    if 0 <= x < img.width and 0 <= y < img.height and col[3] > 0:
        if col[3] == 255:
            img.putpixel((x, y), col)
        else:
            bg = img.getpixel((x, y))
            a = col[3] / 255.0
            inv = 1.0 - a
            out = (
                int(col[0] * a + bg[0] * inv),
                int(col[1] * a + bg[1] * inv),
                int(col[2] * a + bg[2] * inv),
                min(255, int(col[3] + bg[3] * inv)),
            )
            img.putpixel((x, y), out)


def fill_ellipse(
    img: Image.Image,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    col: tuple[int, int, int, int],
) -> None:
    if rx <= 0 or ry <= 0:
        return
    x0 = max(0, int(math.floor(cx - rx - 1)))
    x1 = min(img.width - 1, int(math.ceil(cx + rx + 1)))
    y0 = max(0, int(math.floor(cy - ry - 1)))
    y1 = min(img.height - 1, int(math.ceil(cy + ry + 1)))
    for y in range(y0, y1 + 1):
        dy = (y + 0.5 - cy) / ry
        for x in range(x0, x1 + 1):
            dx = (x + 0.5 - cx) / rx
            if dx * dx + dy * dy <= 1.0:
                put_px(img, x, y, col)


def fill_rect(img: Image.Image, x: int, y: int, w: int, h: int, col: tuple[int, int, int, int]) -> None:
    for yy in range(y, y + h):
        for xx in range(x, x + w):
            put_px(img, xx, yy, col)


def draw_line_px(
    img: Image.Image,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    col: tuple[int, int, int, int],
    thickness: int = 1,
) -> None:
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    for i in range(steps + 1):
        t = i / steps
        x = int(round(x0 + (x1 - x0) * t))
        y = int(round(y0 + (y1 - y0) * t))
        if thickness <= 1:
            put_px(img, x, y, col)
        else:
            r = thickness // 2
            for oy in range(-r, r + 1):
                for ox in range(-r, r + 1):
                    if ox * ox + oy * oy <= r * r + 0.5:
                        put_px(img, x + ox, y + oy, col)


def add_outline(img: Image.Image, outline_col: tuple[int, int, int, int], four_way: bool = True) -> Image.Image:
    out = img.copy()
    px = img.load()
    w, h = img.size
    dirs = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    if not four_way:
        dirs += [(-1, -1), (1, -1), (-1, 1), (1, 1)]
    for y in range(h):
        for x in range(w):
            if px[x, y][3] > 20:
                continue
            for dx, dy in dirs:
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h and px[nx, ny][3] > 120:
                    out.putpixel((x, y), outline_col)
                    break
    return out


def shade_with_ramp(
    img: Image.Image,
    light_dir: tuple[float, float] = (-0.6, -0.8),
    highlight_tint: tuple[int, int, int, int] = (255, 248, 215, 255),
    shadow_tint: tuple[int, int, int, int] = (25, 22, 48, 255),
    strength: float = 0.28,
) -> None:
    """Applique un léger ombrage pixel-art selon la normale locale (haut-gauche éclairé)."""
    w, h = img.size
    src = img.copy()
    spx = src.load()
    for y in range(h):
        for x in range(w):
            c = spx[x, y]
            if c[3] < 200:
                continue
            # Distance au bord haut-gauche vs bas-droit
            up_empty = y == 0 or spx[x, y - 1][3] < 120
            left_empty = x == 0 or spx[x - 1, y][3] < 120
            down_empty = y == h - 1 or spx[x, y + 1][3] < 120
            right_empty = x == w - 1 or spx[x + 1, y][3] < 120
            if (up_empty or left_empty) and not (down_empty and right_empty):
                img.putpixel((x, y), lerp_color(c, highlight_tint, strength))
            elif (down_empty or right_empty) and not (up_empty and left_empty):
                img.putpixel((x, y), lerp_color(c, shadow_tint, strength * 1.15))


def paint_grid(
    grid: list[str],
    palette: dict[str, tuple[int, int, int, int]],
    w: int,
    h: int,
    ox: int = 0,
    oy: int = 0,
) -> Image.Image:
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch in palette:
                put_px(img, x + ox, y + oy, palette[ch])
    return img


def hash2d(x: int, y: int, seed: int = 0) -> int:
    n = (x * 374761393 + y * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return n ^ (n >> 16)
