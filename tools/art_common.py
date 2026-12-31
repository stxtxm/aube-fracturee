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


def fill_ellipse_rows(img, cx, cy, rx, ry, col, y_min=-9999, y_max=9999):
    """fill_ellipse limité à une bande de lignes (bonnets, casques, coupes nettes)."""
    for y in range(max(0, int(cy - ry - 1), y_min), min(img.height - 1, int(cy + ry + 1), y_max) + 1):
        dy = (y + 0.5 - cy) / ry
        for x in range(max(0, int(cx - rx - 1)), min(img.width - 1, int(cx + rx + 1)) + 1):
            dx = (x + 0.5 - cx) / rx
            if dx * dx + dy * dy <= 1.0:
                put_px(img, x, y, col)


def poly(img, pts, col):
    ImageDraw.Draw(img).polygon([(round(x), round(y)) for x, y in pts], fill=col)


def strip(frames, w, h):
    """Bande horizontale d'images de même taille."""
    sheet = Image.new("RGBA", (w * len(frames), h), (0, 0, 0, 0))
    for i, frame in enumerate(frames):
        sheet.alpha_composite(frame, (i * w, 0))
    return sheet


def glow_on_empty(img, gx, gy, rx, ry, col, max_alpha):
    """Halo elliptique posé seulement sur les pixels vides (ne salit ni contour ni objet)."""
    for y in range(int(gy - ry - 1), int(gy + ry + 2)):
        for x in range(int(gx - rx - 1), int(gx + rx + 2)):
            if not (0 <= x < img.width and 0 <= y < img.height) or img.getpixel((x, y))[3] > 0:
                continue
            d = math.hypot((x + 0.5 - gx) / rx, (y + 0.5 - gy) / ry)
            if d < 1.0:
                a = int(max_alpha * (1.0 - d) ** 1.2)
                if a > 6:
                    img.putpixel((x, y), (col[0], col[1], col[2], a))


def tint_near(img, gx, gy, radius, col, k):
    """Teinte les pixels opaques proches d'une source de lumière (reflet du néon sur la matière)."""
    for y in range(max(0, int(gy - radius)), min(img.height, int(gy + radius + 1))):
        for x in range(max(0, int(gx - radius)), min(img.width, int(gx + radius + 1))):
            c = img.getpixel((x, y))
            if c[3] < 200:
                continue
            d = math.hypot(x + 0.5 - gx, y + 0.5 - gy) / radius
            if d < 1.0:
                img.putpixel((x, y), lerp_color(c, (col[0], col[1], col[2], 255), k * (1.0 - d)))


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


# --- Palette néon --------------------------------------------------------------
# Rampes du plus sombre au plus clair, partagées par tous les générateurs.
# Néon froid (CYAN, MAGENTA, VIOLET) = la ville réelle ; GOLD = la lumière marchande de HELIA ;
# blanc frangé de cyan et de magenta = la Rémanence.

def ramp(colors: str) -> list[tuple[int, int, int, int]]:
    return [rgba(c) for c in colors.split()]


INK = rgba("#0b0a1c")  # contour de tout ce qui est dessiné
SHADOW = rgba("#05050f", 110)  # ombre portée au sol
WHITE = rgba("#ffffff")
NIGHT = ramp("#12122b #1b1b3d #282a57 #3a3f78 #5661a6")
CONCRETE = ramp("#1c2136 #262c45 #333a58 #454e6f #616b8e")
STEEL = ramp("#232a45 #39446a #57648f #8391bb #b9c6e6 #e6eeff")
RUST = ramp("#4a2230 #7d3a35 #b85c3c #e08a4e")
CYAN = ramp("#0b3a5c #127aa8 #25c9f0 #8ff0ff #e4fdff")
MAGENTA = ramp("#4a0f47 #98206e #f0358f #ff8cc0 #ffe0ef")
VIOLET = ramp("#261a5e #4f35b0 #8660ff #bda4ff #eee6ff")
GOLD = ramp("#5a3418 #a8652a #f0a744 #ffd583 #fff3cf")
RED = ramp("#5c1230 #b3203f #ff4a55 #ff9a91")
GREEN = ramp("#0d4a45 #1a9068 #4df09b #c0ffd8")
ORANGE = ramp("#7a2c17 #d9501f #ff8436 #ffc08a")  # VITE
CORAL = ramp("#8f2a35 #dd4a4c #ff8274")  # l'écharpe d'Inès
SKIN_LIGHT = ramp("#a96a50 #d99a72 #f5caa0")
SKIN_MEDIUM = ramp("#86523a #b27650 #d39a6e")
SKIN_DARK = ramp("#522d22 #77462f #9a6242")
