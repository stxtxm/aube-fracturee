"""Génération du tileset, des arbres et du sprite héros pour la carte vue du dessus."""

from PIL import Image
import math
from art_common import (
    rgba, lerp_color, put_px, fill_ellipse, fill_rect,
    draw_line_px, add_outline, hash2d
)

TILE = 32

C_GRASS_BASE = rgba("#5db455")
C_GRASS_MID = rgba("#6ac15f")
C_GRASS_LIGHT = rgba("#83d46d")
C_GRASS_DARK = rgba("#479348")
C_GRASS_DEEP = rgba("#35753d")

C_TALL_BG = rgba("#378243")
C_TALL_DARK = rgba("#265d32")
C_TALL_MID = rgba("#4aa34e")
C_TALL_LIGHT = rgba("#78c962")
C_TALL_TIP = rgba("#aee67e")

C_PATH_BASE = rgba("#d8b880")
C_PATH_LIGHT = rgba("#e8cf9e")
C_PATH_DARK = rgba("#ba965f")
C_PATH_PEBBLE = rgba("#997543")
C_PATH_RIM = rgba("#8c6b3d")

C_SAND_BASE = rgba("#ead59e")
C_SAND_LIGHT = rgba("#f5e6bc")
C_SAND_DARK = rgba("#d1b577")
C_SAND_SPECK = rgba("#b8995d")

C_WATER_DEEP = rgba("#2c74bd")
C_WATER_MID = rgba("#3b8fd4")
C_WATER_SHALLOW = rgba("#62bae6")
C_WATER_FOAM = rgba("#c9f2ff")
C_WATER_SPARK = rgba("#f2fbff")

C_OUTLINE = rgba("#241914")
C_WOOD_DARK = rgba("#543521")
C_WOOD_MID = rgba("#7a4f30")
C_WOOD_LIGHT = rgba("#a36f45")
C_WOOD_HI = rgba("#c6905e")

C_ROOF_DARK = rgba("#872d29")
C_ROOF_MID = rgba("#b84339")
C_ROOF_LIGHT = rgba("#d9614c")
C_ROOF_HI = rgba("#ed8668")

C_WALL_BASE = rgba("#f2e4c9")
C_WALL_SHADE = rgba("#d6c29f")
C_STONE_MID = rgba("#8b8d94")
C_STONE_DARK = rgba("#5e6068")
C_STONE_LIGHT = rgba("#b3b6bd")


def _draw_grass_tile(img: Image.Image, ox: int, oy: int, variant: int) -> None:
    for y in range(TILE):
        for x in range(TILE):
            n = hash2d(x + variant * 37, y + variant * 19, 11)
            if n % 17 == 0:
                c = C_GRASS_LIGHT
            elif n % 11 == 0:
                c = C_GRASS_MID
            elif n % 19 == 0:
                c = C_GRASS_DARK
            else:
                c = C_GRASS_BASE if (x + y + variant) % 3 != 0 else C_GRASS_MID
            put_px(img, ox + x, oy + y, c)
    tufts = [(6, 10), (22, 7), (14, 24), (26, 20)]
    for i, (tx, ty) in enumerate(tufts):
        if (i + variant) % 2 == 0 or variant == 0:
            hx = (tx + variant * 5) % 26 + 3
            hy = (ty + variant * 7) % 24 + 5
            put_px(img, ox + hx, oy + hy, C_GRASS_DEEP)
            put_px(img, ox + hx + 1, oy + hy, C_GRASS_DEEP)
            put_px(img, ox + hx - 1, oy + hy - 1, C_GRASS_DARK)
            put_px(img, ox + hx, oy + hy - 2, C_GRASS_LIGHT)
            put_px(img, ox + hx + 2, oy + hy - 1, C_GRASS_LIGHT)
    if variant == 2:
        for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            put_px(img, ox + 10 + dx, oy + 14 + dy, C_GRASS_LIGHT)
        put_px(img, ox + 10, oy + 14, C_GRASS_DARK)
    elif variant == 3:
        # Petite pousse dorée / trèfle discret
        for dx, dy in [(-1, 0), (1, 0), (0, -1)]:
            put_px(img, ox + 21 + dx, oy + 18 + dy, rgba("#a6e374"))
        put_px(img, ox + 21, oy + 18, C_GRASS_DARK)


def _draw_path_base(img: Image.Image, ox: int, oy: int, variant: int) -> None:
    for y in range(TILE):
        for x in range(TILE):
            n = hash2d(x + variant * 23, y + variant * 13, 31)
            if n % 13 == 0:
                c = C_PATH_LIGHT
            elif n % 9 == 0:
                c = C_PATH_DARK
            else:
                c = C_PATH_BASE
            put_px(img, ox + x, oy + y, c)
    for i in range(5):
        n = hash2d(i + variant * 7, variant, 45)
        px = 5 + (n % 21)
        py = 5 + ((n >> 5) % 21)
        put_px(img, ox + px, oy + py, C_PATH_PEBBLE)
        put_px(img, ox + px + 1, oy + py, C_PATH_DARK)
        put_px(img, ox + px, oy + py - 1, C_PATH_LIGHT)
        if i % 2 == 0:
            put_px(img, ox + px + 1, oy + py + 1, C_PATH_RIM)


def _edge_distance(x: int, y: int, has_n: bool, has_e: bool, has_s: bool, has_w: bool) -> float:
    dx = 99.0
    dy = 99.0
    if has_w:
        dx = min(dx, float(x))
    if has_e:
        dx = min(dx, float(TILE - 1 - x))
    if has_n:
        dy = min(dy, float(y))
    if has_s:
        dy = min(dy, float(TILE - 1 - y))
    if dx < 5.0 and dy < 5.0:
        return max(0.0, 5.0 - math.hypot(5.0 - dx, 5.0 - dy))
    return min(dx, dy)


def _draw_path_autotile(img: Image.Image, ox: int, oy: int, mask: int) -> None:
    _draw_path_base(img, ox, oy, mask % 4)
    has_n = bool(mask & 1)
    has_e = bool(mask & 2)
    has_s = bool(mask & 4)
    has_w = bool(mask & 8)

    for y in range(TILE):
        for x in range(TILE):
            d = _edge_distance(x, y, has_n, has_e, has_s, has_w)
            wob = 0.6 if (hash2d(x, y, 77) % 3 == 0) else -0.4
            dw = d + wob
            if dw <= 1.2:
                put_px(img, ox + x, oy + y, C_GRASS_BASE)
            elif dw <= 2.4:
                put_px(img, ox + x, oy + y, C_GRASS_DARK)
            elif dw <= 3.3:
                put_px(img, ox + x, oy + y, C_PATH_RIM if (x + y) % 2 == 0 else C_GRASS_MID)
            elif dw <= 4.3:
                put_px(img, ox + x, oy + y, C_PATH_DARK)


def _draw_sand_tile(img: Image.Image, ox: int, oy: int, variant: int) -> None:
    for y in range(TILE):
        for x in range(TILE):
            n = hash2d(x + variant * 17, y + variant * 29, 91)
            if n % 15 == 0:
                c = C_SAND_LIGHT
            elif n % 11 == 0:
                c = C_SAND_DARK
            elif n % 29 == 0:
                c = C_SAND_SPECK
            else:
                c = C_SAND_BASE
            put_px(img, ox + x, oy + y, c)


def _draw_water_tile(img: Image.Image, ox: int, oy: int, mask: int, frame: int) -> None:
    has_n = bool(mask & 1)
    has_e = bool(mask & 2)
    has_s = bool(mask & 4)
    has_w = bool(mask & 8)
    phase = frame * (math.tau / 3.0)

    for y in range(TILE):
        for x in range(TILE):
            d = _edge_distance(x, y, has_n, has_e, has_s, has_w)
            ripple = math.sin(x * 0.42 + phase) * 0.6 + math.cos(y * 0.55 - phase) * 0.5
            dw = d + ripple * 0.7

            if dw <= 1.4:
                put_px(img, ox + x, oy + y, C_SAND_BASE)
            elif dw <= 2.5:
                put_px(img, ox + x, oy + y, C_SAND_DARK)
            elif dw <= 4.0:
                put_px(img, ox + x, oy + y, C_WATER_FOAM if dw <= 3.2 else C_WATER_SHALLOW)
            elif dw <= 7.0:
                put_px(img, ox + x, oy + y, C_WATER_SHALLOW)
            else:
                wave = math.sin(y * 0.55 + math.sin(x * 0.28 + phase) * 1.4 + phase)
                shimmer = hash2d(x + frame * 3, y, 307)
                if wave > 0.76 and shimmer % 3 == 0:
                    put_px(img, ox + x, oy + y, C_WATER_SHALLOW)
                elif wave < -0.58:
                    put_px(img, ox + x, oy + y, C_WATER_DEEP)
                else:
                    put_px(img, ox + x, oy + y, C_WATER_MID)

    if mask == 0:
        for i in range(3):
            sx = (5 + i * 10 + frame * 6) % 23 + 4
            sy = (7 + i * 9 + frame * 2) % 20 + 5
            put_px(img, ox + sx, oy + sy, C_WATER_FOAM)
            put_px(img, ox + sx + 1, oy + sy, C_WATER_SPARK)
            put_px(img, ox + sx + 2, oy + sy, C_WATER_FOAM)


def _draw_tall_grass_base(img: Image.Image, ox: int, oy: int) -> None:
    _draw_grass_tile(img, ox, oy, 1)
    for y in range(2, 30):
        for x in range(2, 30):
            if x in (2, 29) and y in (2, 29):
                continue
            n = hash2d(x, y, 419)
            if n % 7 == 0:
                put_px(img, ox + x, oy + y, C_TALL_DARK)
            elif n % 5 == 0:
                put_px(img, ox + x, oy + y, C_TALL_MID)
            else:
                put_px(img, ox + x, oy + y, C_TALL_BG)


def _draw_tall_grass_overlay(img: Image.Image, ox: int, oy: int, frame: int) -> None:
    lean = 1 if frame == 1 else 0
    rows = [12, 19, 25, 30]
    for r_idx, ry in enumerate(rows):
        for col in range(5):
            bx = 4 + col * 6 + (r_idx % 2) * 2
            if bx > 29:
                continue
            h = 8 + (col % 2) * 2
            for dy in range(h):
                t = dy / max(1, h - 1)
                ox_lean = int(round((1.0 - t) * (lean + ((col + r_idx) % 2) * 0.5)))
                px_x = ox + bx + ox_lean
                px_y = oy + ry - (h - 1 - dy)
                if dy == 0:
                    c = C_TALL_TIP
                elif dy < 3:
                    c = C_TALL_LIGHT
                elif dy < 6:
                    c = C_TALL_MID
                else:
                    c = C_TALL_DARK
                put_px(img, px_x, px_y, c)
                if dy >= 3:
                    put_px(img, px_x + 1, px_y, C_TALL_DARK if dy > 5 else C_TALL_MID)
                    put_px(img, px_x - 1, px_y, C_TALL_MID if dy < 5 else C_TALL_DARK)


def _draw_flower_tile(img: Image.Image, ox: int, oy: int, variant: int) -> None:
    _draw_grass_tile(img, ox, oy, variant)
    palettes = [
        (rgba("#fff6d6"), rgba("#f2b63d")),
        (rgba("#ff96b2"), rgba("#ffd966")),
        (rgba("#9cd1ff"), rgba("#fff4ad")),
        (rgba("#f57364"), rgba("#ffe478")),
    ]
    petal, center = palettes[variant % len(palettes)]
    spots = [(9, 12), (21, 9), (16, 22), (24, 24)]
    for idx, (fx, fy) in enumerate(spots):
        if idx == 3 and variant % 2 == 1:
            continue
        put_px(img, ox + fx, oy + fy + 3, C_GRASS_DEEP)
        put_px(img, ox + fx, oy + fy + 2, C_TALL_MID)
        put_px(img, ox + fx - 1, oy + fy + 2, C_GRASS_DARK)
        for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, -1), (-1, 1), (1, 1)]:
            put_px(img, ox + fx + dx, oy + fy + dy, petal)
        put_px(img, ox + fx, oy + fy, center)


def _draw_building_tiles(img: Image.Image, row: int) -> None:
    oy = row * TILE
    for col in range(4):
        ox = col * TILE
        for y in range(TILE):
            for x in range(TILE):
                shingle_row = y // 6
                shift = (shingle_row % 2) * 4
                sx = (x + shift) % 8
                sy = y % 6
                if sy == 5 or (sy == 4 and (sx == 0 or sx == 7)):
                    c = C_ROOF_DARK
                elif sy == 0:
                    c = C_ROOF_HI if shingle_row < 2 else C_ROOF_LIGHT
                elif sx == 0:
                    c = C_ROOF_DARK
                elif sx <= 3 and sy <= 2:
                    c = C_ROOF_LIGHT
                else:
                    c = C_ROOF_MID
                put_px(img, ox + x, oy + y, c)
        if col != 3:
            fill_rect(img, ox, oy + 28, TILE, 4, C_WOOD_DARK)
            fill_rect(img, ox, oy + 29, TILE, 2, C_WOOD_MID)
        if col == 0:
            fill_rect(img, ox, oy, 3, TILE, C_ROOF_DARK)
            fill_rect(img, ox, oy, 1, TILE, C_OUTLINE)
        elif col == 2:
            fill_rect(img, ox + TILE - 3, oy, 3, TILE, C_ROOF_DARK)
            fill_rect(img, ox + TILE - 1, oy, 1, TILE, C_OUTLINE)
        elif col == 3:
            fill_rect(img, ox + 10, oy + 2, 14, 18, C_STONE_DARK)
            fill_rect(img, ox + 11, oy + 3, 12, 16, C_STONE_MID)
            fill_rect(img, ox + 9, oy + 1, 16, 4, C_STONE_LIGHT)
            fill_rect(img, ox + 11, oy + 1, 12, 2, C_STONE_DARK)

    for col in [4, 5, 6]:
        ox = col * TILE
        fill_rect(img, ox, oy, TILE, TILE, C_WALL_BASE)
        fill_rect(img, ox, oy, TILE, 4, C_WALL_SHADE)
        fill_rect(img, ox, oy + 24, TILE, 8, C_STONE_MID)
        for sx in range(0, TILE, 8):
            fill_rect(img, ox + sx, oy + 24, 7, 3, C_STONE_LIGHT)
            fill_rect(img, ox + sx, oy + 28, 7, 3, C_STONE_DARK)
            draw_line_px(img, ox + sx + 7, oy + 24, ox + sx + 7, oy + 31, C_STONE_DARK)
        fill_rect(img, ox, oy, 3, 24, C_WOOD_MID)
        fill_rect(img, ox + 29, oy, 3, 24, C_WOOD_MID)
        fill_rect(img, ox, oy + 22, TILE, 2, C_WOOD_DARK)

        if col == 5:
            fill_rect(img, ox + 7, oy + 6, 18, 14, C_WOOD_DARK)
            fill_rect(img, ox + 9, oy + 8, 14, 10, rgba("#ffd778"))
            fill_rect(img, ox + 10, oy + 9, 5, 4, rgba("#fff7cc"))
            fill_rect(img, ox + 15, oy + 8, 2, 10, C_WOOD_DARK)
            fill_rect(img, ox + 9, oy + 13, 14, 2, C_WOOD_DARK)
            fill_rect(img, ox + 6, oy + 19, 20, 4, C_WOOD_MID)
            for fx in [9, 14, 19, 22]:
                put_px(img, ox + fx, oy + 18, rgba("#4aa34e"))
                put_px(img, ox + fx, oy + 17, rgba("#f26b63") if fx % 2 else rgba("#ffe478"))
        elif col == 6:
            fill_rect(img, ox + 5, oy + 4, 22, 28, C_WOOD_DARK)
            fill_rect(img, ox + 7, oy + 6, 18, 26, C_WOOD_MID)
            for plank in [11, 16, 21]:
                draw_line_px(img, ox + plank, oy + 6, ox + plank, oy + 31, C_WOOD_DARK)
            fill_rect(img, ox + 8, oy + 7, 16, 2, C_WOOD_LIGHT)
            fill_rect(img, ox + 20, oy + 17, 3, 4, rgba("#efc75e"))
            fill_rect(img, ox + 6, oy + 30, 20, 2, rgba("#c96b4b"))
            fill_rect(img, ox + 1, oy + 8, 4, 6, C_OUTLINE)
            fill_rect(img, ox + 2, oy + 9, 2, 4, rgba("#ffe278"))

    ox = 7 * TILE
    _draw_grass_tile(img, ox, oy, 3)
    fill_ellipse(img, ox + 16, oy + 28, 9, 3, rgba("#1e3b21", 110))
    fill_rect(img, ox + 14, oy + 18, 4, 11, C_WOOD_DARK)
    fill_rect(img, ox + 15, oy + 18, 2, 10, C_WOOD_MID)
    fill_rect(img, ox + 5, oy + 5, 22, 15, C_OUTLINE)
    fill_rect(img, ox + 6, oy + 6, 20, 13, C_WOOD_MID)
    fill_rect(img, ox + 7, oy + 7, 18, 11, C_WOOD_LIGHT)
    fill_rect(img, ox + 8, oy + 8, 16, 2, C_WOOD_HI)
    put_px(img, ox + 8, oy + 8, C_STONE_LIGHT)
    put_px(img, ox + 23, oy + 8, C_STONE_LIGHT)
    draw_line_px(img, ox + 9, oy + 11, ox + 21, oy + 11, C_WOOD_DARK)
    draw_line_px(img, ox + 9, oy + 14, ox + 18, oy + 14, C_WOOD_DARK)


def _draw_sand_autotile(img: Image.Image, ox: int, oy: int, mask: int) -> None:
    _draw_sand_tile(img, ox, oy, mask % 2)
    has_n = bool(mask & 1)
    has_e = bool(mask & 2)
    has_s = bool(mask & 4)
    has_w = bool(mask & 8)

    for y in range(TILE):
        for x in range(TILE):
            d = _edge_distance(x, y, has_n, has_e, has_s, has_w)
            wob = 0.65 if (hash2d(x, y, 131) % 3 == 0) else -0.45
            dw = d + wob
            if dw <= 1.4:
                put_px(img, ox + x, oy + y, C_GRASS_BASE)
            elif dw <= 2.6:
                put_px(img, ox + x, oy + y, C_GRASS_DARK)
            elif dw <= 3.6:
                put_px(img, ox + x, oy + y, C_SAND_DARK)


def build_tileset(out_path: str) -> None:
    img = Image.new("RGBA", (TILE * 16, TILE * 9), (0, 0, 0, 0))
    for v in range(4):
        _draw_grass_tile(img, v * TILE, 0, v)
    _draw_sand_tile(img, 4 * TILE, 0, 0)
    _draw_sand_tile(img, 5 * TILE, 0, 1)
    _draw_tall_grass_base(img, 6 * TILE, 0)
    for v in range(4):
        _draw_flower_tile(img, (7 + v) * TILE, 0, v)

    for m in range(16):
        _draw_path_autotile(img, m * TILE, TILE, m)

    for f in range(3):
        for m in range(16):
            _draw_water_tile(img, m * TILE, (2 + f) * TILE, m, f)

    _draw_tall_grass_overlay(img, 0, 5 * TILE, 0)
    _draw_tall_grass_overlay(img, TILE, 5 * TILE, 1)
    _draw_building_tiles(img, 6)
    _draw_building_upper_tiles(img, 7)
    for m in range(16):
        _draw_sand_autotile(img, m * TILE, 8 * TILE, m)
    img.save(out_path)


def _draw_building_upper_tiles(img: Image.Image, row: int) -> None:
    """Tuiles complémentaires de toit (faîtage) et d'étage avec ombre d'avant-toit."""
    oy = row * TILE
    for col in range(4):
        ox = col * TILE
        for y in range(TILE):
            for x in range(TILE):
                shingle_row = y // 6
                shift = (shingle_row % 2) * 4
                sx = (x + shift) % 8
                sy = y % 6
                if y < 5:
                    c = C_ROOF_HI if y >= 2 else C_ROOF_MID
                elif y == 5:
                    c = C_ROOF_DARK
                elif sy == 5 or (sy == 4 and (sx == 0 or sx == 7)):
                    c = C_ROOF_DARK
                elif sy == 0:
                    c = C_ROOF_HI if shingle_row < 2 else C_ROOF_LIGHT
                elif sx == 0:
                    c = C_ROOF_DARK
                elif sx <= 3 and sy <= 2:
                    c = C_ROOF_LIGHT
                else:
                    c = C_ROOF_MID
                put_px(img, ox + x, oy + y, c)
        if col == 0:
            fill_rect(img, ox, oy, 3, TILE, C_ROOF_DARK)
            fill_rect(img, ox, oy, 1, TILE, C_OUTLINE)
        elif col == 2:
            fill_rect(img, ox + TILE - 3, oy, 3, TILE, C_ROOF_DARK)
            fill_rect(img, ox + TILE - 1, oy, 1, TILE, C_OUTLINE)
        elif col == 3:
            fill_rect(img, ox + 10, oy + 4, 14, 18, C_STONE_DARK)
            fill_rect(img, ox + 11, oy + 5, 12, 16, C_STONE_MID)
            fill_rect(img, ox + 9, oy + 3, 16, 4, C_STONE_LIGHT)
            fill_rect(img, ox + 11, oy + 3, 12, 2, C_STONE_DARK)

    # Murs d'étage sous l'avant-toit (avec poutres et fenêtre haute)
    for col in [4, 5]:
        ox = col * TILE
        fill_rect(img, ox, oy, TILE, TILE, C_WALL_BASE)
        fill_rect(img, ox, oy, TILE, 6, C_WALL_SHADE)
        fill_rect(img, ox, oy, TILE, 2, rgba("#543521", 150))
        fill_rect(img, ox, oy, 3, TILE, C_WOOD_MID)
        fill_rect(img, ox + 29, oy, 3, TILE, C_WOOD_MID)
        fill_rect(img, ox, oy + 30, TILE, 2, C_WOOD_DARK)
        if col == 5:
            fill_rect(img, ox + 8, oy + 9, 16, 14, C_WOOD_DARK)
            fill_rect(img, ox + 10, oy + 11, 12, 10, rgba("#ffd778"))
            fill_rect(img, ox + 11, oy + 12, 4, 4, rgba("#fff7cc"))
            fill_rect(img, ox + 15, oy + 11, 2, 10, C_WOOD_DARK)
            fill_rect(img, ox + 10, oy + 15, 12, 2, C_WOOD_DARK)


def _draw_oak_tree(img: Image.Image, ox: int, oy: int) -> None:
    fill_ellipse(img, ox + 24, oy + 49, 17, 5, rgba("#1b3d20", 120))
    tree_body = Image.new("RGBA", (48, 56), (0, 0, 0, 0))
    fill_rect(tree_body, 19, 31, 10, 18, C_WOOD_DARK)
    fill_rect(tree_body, 20, 31, 7, 18, C_WOOD_MID)
    fill_rect(tree_body, 21, 32, 3, 16, C_WOOD_LIGHT)
    fill_rect(tree_body, 17, 45, 4, 4, C_WOOD_MID)
    fill_rect(tree_body, 27, 45, 4, 4, C_WOOD_DARK)

    for cx, cy, rx, ry in [(24, 24, 18, 15), (14, 27, 11, 10), (34, 27, 11, 10), (24, 15, 14, 12)]:
        fill_ellipse(tree_body, cx, cy, rx, ry, rgba("#255731"))
    for cx, cy, rx, ry in [(24, 22, 16, 13), (14, 25, 10, 8), (33, 25, 10, 8), (24, 13, 13, 10)]:
        fill_ellipse(tree_body, cx, cy, rx, ry, rgba("#3b8744"))
    for cx, cy, rx, ry in [(22, 18, 13, 9), (14, 22, 7, 6), (31, 21, 7, 5), (23, 11, 10, 7)]:
        fill_ellipse(tree_body, cx, cy, rx, ry, rgba("#5bb352"))
    for cx, cy, rx, ry in [(20, 12, 7, 5), (13, 19, 4, 3), (27, 14, 4, 3)]:
        fill_ellipse(tree_body, cx, cy, rx, ry, rgba("#86d868"))

    for y in range(6, 36):
        for x in range(6, 42):
            c = tree_body.getpixel((x, y))
            if c[3] > 200 and c != C_WOOD_MID and c != C_WOOD_DARK:
                n = hash2d(x, y, 201)
                if n % 11 == 0 and y < 26:
                    put_px(tree_body, x, y, rgba("#a4ea7b"))
                elif n % 9 == 0 and y > 22:
                    put_px(tree_body, x, y, rgba("#255731"))

    outlined = add_outline(tree_body, rgba("#1b2e1b"))
    img.alpha_composite(outlined, (ox, oy))


def _draw_pine_tree(img: Image.Image, ox: int, oy: int) -> None:
    fill_ellipse(img, ox + 24, oy + 49, 15, 5, rgba("#1b3d20", 120))
    tree = Image.new("RGBA", (48, 56), (0, 0, 0, 0))
    fill_rect(tree, 20, 38, 8, 11, C_WOOD_DARK)
    fill_rect(tree, 21, 38, 5, 11, C_WOOD_MID)
    for base_y, half_w, height in [(40, 17, 16), (30, 14, 15), (20, 10, 14)]:
        for dy in range(height):
            t = dy / max(1, height - 1)
            w_here = max(1, int(round(half_w * t)))
            y = base_y - (height - 1 - dy)
            for dx in range(-w_here, w_here + 1):
                x = 24 + dx
                if dy >= height - 2:
                    c = rgba("#1e472d")
                elif dx < -w_here // 3 and dy < height - 3:
                    c = rgba("#53a656")
                elif dx > w_here // 2:
                    c = rgba("#265d37")
                else:
                    c = rgba("#357e46")
                if dy < 3 and abs(dx) <= 2:
                    c = rgba("#78c966")
                put_px(tree, x, y, c)
    outlined = add_outline(tree, rgba("#162619"))
    img.alpha_composite(outlined, (ox, oy))


def _draw_dawn_tree(img: Image.Image, ox: int, oy: int) -> None:
    """Chêne aux reflets dorés d'aube pour varier les lisières."""
    fill_ellipse(img, ox + 24, oy + 49, 17, 5, rgba("#1b3d20", 120))
    tree_body = Image.new("RGBA", (48, 56), (0, 0, 0, 0))
    fill_rect(tree_body, 19, 31, 10, 18, C_WOOD_DARK)
    fill_rect(tree_body, 20, 31, 7, 18, C_WOOD_MID)
    fill_rect(tree_body, 21, 32, 3, 16, C_WOOD_LIGHT)
    fill_rect(tree_body, 17, 45, 4, 4, C_WOOD_MID)
    fill_rect(tree_body, 27, 45, 4, 4, C_WOOD_DARK)

    for cx, cy, rx, ry in [(24, 24, 18, 15), (14, 27, 11, 10), (34, 27, 11, 10), (24, 15, 14, 12)]:
        fill_ellipse(tree_body, cx, cy, rx, ry, rgba("#2e5f36"))
    for cx, cy, rx, ry in [(24, 22, 16, 13), (14, 25, 10, 8), (33, 25, 10, 8), (24, 13, 13, 10)]:
        fill_ellipse(tree_body, cx, cy, rx, ry, rgba("#4f994a"))
    for cx, cy, rx, ry in [(22, 18, 13, 9), (14, 22, 7, 6), (31, 21, 7, 5), (23, 11, 10, 7)]:
        fill_ellipse(tree_body, cx, cy, rx, ry, rgba("#7ec258"))
    for cx, cy, rx, ry in [(20, 12, 7, 5), (13, 19, 4, 3), (27, 14, 4, 3)]:
        fill_ellipse(tree_body, cx, cy, rx, ry, rgba("#c8df6e"))

    for y in range(6, 36):
        for x in range(6, 42):
            c = tree_body.getpixel((x, y))
            if c[3] > 200 and c != C_WOOD_MID and c != C_WOOD_DARK:
                n = hash2d(x, y, 311)
                if n % 12 == 0 and y < 24:
                    put_px(tree_body, x, y, rgba("#f2e585"))
                elif n % 9 == 0 and y > 22:
                    put_px(tree_body, x, y, rgba("#2e5f36"))

    outlined = add_outline(tree_body, rgba("#1b2e1b"))
    img.alpha_composite(outlined, (ox, oy))


def build_trees(out_path: str) -> None:
    img = Image.new("RGBA", (144, 56), (0, 0, 0, 0))
    _draw_oak_tree(img, 0, 0)
    _draw_pine_tree(img, 48, 0)
    _draw_dawn_tree(img, 96, 0)
    img.save(out_path)


def _draw_hero_frame(direction: int, frame: int) -> Image.Image:
    """Dessine une frame 32x44 du héros.
    Colonnes (0..7) :
      0: Idle A, 1: Idle B (respiration), 2: Idle Clignement,
      3: Marche Contact G, 4: Marche Passage G,
      5: Marche Contact D, 6: Marche Passage D,
      7: Élan / Fente légère.
    """
    w, h = 32, 44
    sprite = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    SKIN = rgba("#f5caa0")
    SKIN_D = rgba("#dfaa7e")
    CHEEK = rgba("#f2a488")
    HAIR = rgba("#633722")
    HAIR_L = rgba("#935736")
    SCARF = rgba("#d97856")
    SCARF_D = rgba("#a64c3c")
    SCARF_L = rgba("#f6ad79")
    TUNIC = rgba("#39747a")
    TUNIC_D = rgba("#24515c")
    TUNIC_L = rgba("#72aaa0")
    BELT = rgba("#6b4428")
    GOLD = rgba("#f2ca5c")
    PANTS = rgba("#32364a")
    BOOT = rgba("#4d3121")
    BOOT_L = rgba("#704b33")
    STEEL = rgba("#cad5e3")
    HILT = rgba("#c99d43")
    EYE = rgba("#1f1614")

    # Cycle de marche et respiration
    is_blink = (frame == 2)
    if frame == 0 or is_blink:
        bob = 0
        head_bob = 0
        step_l = 0
        step_r = 0
        scarf_wave = 0
        scarf_out = 0
    elif frame == 1:
        bob = 0
        head_bob = 1
        step_l = 0
        step_r = 0
        scarf_wave = 1
        scarf_out = 1
    elif frame == 3:  # Contact G
        bob = 1
        head_bob = 1
        step_l = -2
        step_r = 2
        scarf_wave = 1
        scarf_out = 1
    elif frame == 4:  # Passage G (sommet du pas)
        bob = -1
        head_bob = -1
        step_l = -1
        step_r = 0
        scarf_wave = -1
        scarf_out = 2
    elif frame == 5:  # Contact D
        bob = 1
        head_bob = 1
        step_l = 2
        step_r = -2
        scarf_wave = 1
        scarf_out = 1
    elif frame == 6:  # Passage D (sommet du pas)
        bob = -1
        head_bob = -1
        step_l = 0
        step_r = -1
        scarf_wave = -1
        scarf_out = 2
    else:  # Frame 7 : brise / demi-pas
        bob = 0
        head_bob = 0
        step_l = 1
        step_r = -1
        scarf_wave = 0
        scarf_out = 2

    cx = 16

    if direction == 0:
        fill_rect(sprite, cx - 7, 20 + bob, 14, 11, SCARF_D)
        fill_rect(sprite, cx - 5, 31, 4, 6, PANTS)
        fill_rect(sprite, cx + 1, 31, 4, 6, PANTS)
        ly = 36 + (step_l // 2)
        ry = 36 + (step_r // 2)
        fill_rect(sprite, cx - 6, ly, 5, 5, BOOT)
        fill_rect(sprite, cx - 5, ly + 1, 3, 2, BOOT_L)
        fill_rect(sprite, cx + 1, ry, 5, 5, BOOT)
        fill_rect(sprite, cx + 2, ry + 1, 3, 2, BOOT_L)

        draw_line_px(sprite, cx - 8, 16 + bob, cx - 5, 22 + bob, HILT, 2)
        put_px(sprite, cx - 9, 14 + bob, GOLD)

        fill_rect(sprite, cx - 6, 20 + bob, 12, 12, TUNIC)
        fill_rect(sprite, cx - 6, 20 + bob, 3, 11, TUNIC_L)
        fill_rect(sprite, cx + 3, 21 + bob, 3, 10, TUNIC_D)
        fill_rect(sprite, cx - 6, 28 + bob, 12, 3, BELT)
        fill_rect(sprite, cx - 2, 28 + bob, 4, 3, GOLD)
        fill_rect(sprite, cx - 1, 23 + bob, 2, 1, GOLD)
        fill_rect(sprite, cx - 1, 24 + bob, 2, 3, TUNIC_D)
        put_px(sprite, cx, 24 + bob, GOLD)
        put_px(sprite, cx - 1, 25 + bob, GOLD)
        put_px(sprite, cx + 1, 25 + bob, GOLD)
        put_px(sprite, cx, 26 + bob, GOLD)

        arm_l = step_r // 2
        arm_r = step_l // 2
        fill_rect(sprite, cx - 9, 21 + bob + arm_l, 3, 7, TUNIC_D)
        fill_rect(sprite, cx - 9, 27 + bob + arm_l, 3, 3, SKIN)
        fill_rect(sprite, cx + 6, 21 + bob + arm_r, 3, 7, TUNIC_D)
        fill_rect(sprite, cx + 6, 27 + bob + arm_r, 3, 3, SKIN)

        fill_rect(sprite, cx - 7, 19 + bob, 14, 4, SCARF)
        fill_rect(sprite, cx - 5, 19 + bob, 10, 2, SCARF_L)
        fill_rect(sprite, cx + 3 + (1 if scarf_out > 1 else 0), 22 + bob + scarf_wave, 4, 6, SCARF)
        fill_rect(sprite, cx + 4 + (1 if scarf_out > 1 else 0), 26 + bob + scarf_wave, 3, 3, SCARF_D)

        hy = 11 + head_bob
        fill_ellipse(sprite, cx, hy, 7, 7, SKIN)
        fill_rect(sprite, cx - 4, hy + 6, 8, 1, SKIN_D)
        put_px(sprite, cx - 5, hy + 3, CHEEK)
        put_px(sprite, cx + 4, hy + 3, CHEEK)
        if is_blink:
            fill_rect(sprite, cx - 4, hy + 1, 2, 1, EYE)
            fill_rect(sprite, cx + 2, hy + 1, 2, 1, EYE)
        else:
            fill_rect(sprite, cx - 4, hy, 2, 3, EYE)
            fill_rect(sprite, cx + 2, hy, 2, 3, EYE)
            put_px(sprite, cx - 4, hy, rgba("#ffffff"))
            put_px(sprite, cx + 2, hy, rgba("#ffffff"))
        fill_ellipse(sprite, cx, hy - 4, 8, 4, HAIR)
        fill_rect(sprite, cx - 7, hy - 5, 3, 5, HAIR)
        fill_rect(sprite, cx + 4, hy - 5, 3, 5, HAIR)
        fill_rect(sprite, cx - 4, hy - 7, 8, 3, HAIR_L)
        fill_rect(sprite, cx - 4, hy - 3, 2, 3, HAIR)
        fill_rect(sprite, cx + 1, hy - 3, 2, 2, HAIR)
        put_px(sprite, cx - 6, hy - 7, HAIR_L)
        put_px(sprite, cx + 5, hy - 7, HAIR)

    elif direction == 1:
        ly = 36 + (step_l // 2)
        ry = 36 + (step_r // 2)
        fill_rect(sprite, cx - 5, 31, 4, 6, PANTS)
        fill_rect(sprite, cx + 1, 31, 4, 6, PANTS)
        fill_rect(sprite, cx - 6, ly, 5, 5, BOOT)
        fill_rect(sprite, cx + 1, ry, 5, 5, BOOT)

        fill_rect(sprite, cx - 6, 20 + bob, 12, 12, TUNIC)
        fill_rect(sprite, cx - 6, 28 + bob, 12, 3, BELT)
        fill_rect(sprite, cx - 1, 23 + bob, 2, 5, TUNIC_D)
        put_px(sprite, cx, 24 + bob, GOLD)
        put_px(sprite, cx - 1, 25 + bob, GOLD)
        put_px(sprite, cx + 1, 25 + bob, GOLD)
        put_px(sprite, cx, 26 + bob, GOLD)

        arm_l = step_r // 2
        arm_r = step_l // 2
        fill_rect(sprite, cx - 9, 21 + bob + arm_l, 3, 7, TUNIC_D)
        fill_rect(sprite, cx - 9, 27 + bob + arm_l, 3, 3, SKIN_D)
        fill_rect(sprite, cx + 6, 21 + bob + arm_r, 3, 7, TUNIC_D)
        fill_rect(sprite, cx + 6, 27 + bob + arm_r, 3, 3, SKIN_D)

        draw_line_px(sprite, cx - 6, 30 + bob, cx + 6, 17 + bob, BELT, 3)
        draw_line_px(sprite, cx + 5, 18 + bob, cx + 8, 14 + bob, HILT, 2)
        put_px(sprite, cx + 9, 13 + bob, GOLD)

        fill_rect(sprite, cx - 7, 19 + bob, 14, 4, SCARF)
        fill_rect(sprite, cx - 4 + scarf_wave, 22 + bob, 7, 8 + (1 if scarf_out > 1 else 0), SCARF)
        fill_rect(sprite, cx - 3 + scarf_wave, 27 + bob, 5, 4, SCARF_D)

        hy = 11 + head_bob
        fill_ellipse(sprite, cx, hy - 1, 7, 7, HAIR)
        fill_ellipse(sprite, cx - 1, hy - 4, 5, 3, HAIR_L)
        fill_rect(sprite, cx - 6, hy + 3, 12, 3, HAIR)

    else:
        if frame == 3:
            stride_f = -4
            foot_lift_f = -1
            foot_lift_b = 0
        elif frame == 4:
            stride_f = -2
            foot_lift_f = -2
            foot_lift_b = 0
        elif frame == 5:
            stride_f = 4
            foot_lift_f = 0
            foot_lift_b = -1
        elif frame == 6:
            stride_f = 2
            foot_lift_f = 0
            foot_lift_b = -2
        elif frame == 7:
            stride_f = 1
            foot_lift_f = 0
            foot_lift_b = 0
        else:
            stride_f = 0
            foot_lift_f = 0
            foot_lift_b = 0
        stride_b = -stride_f

        draw_line_px(sprite, cx, 31, cx + stride_b, 37, PANTS, 3)
        fill_rect(sprite, cx - 2 + stride_b, 36 + foot_lift_b, 5, 5, BOOT)
        draw_line_px(sprite, cx, 31, cx + stride_f, 37, PANTS, 3)
        fill_rect(sprite, cx - 2 + stride_f, 36 + foot_lift_f, 5, 5, BOOT_L)
        fill_rect(sprite, cx - 2 + stride_f, 38 + foot_lift_f, 5, 3, BOOT)

        draw_line_px(sprite, cx + 3, 21 + bob, cx + 9, 28 + bob, STEEL, 2)
        draw_line_px(sprite, cx + 1, 17 + bob, cx + 5, 20 + bob, HILT, 2)

        fill_rect(sprite, cx - 5, 20 + bob, 10, 12, TUNIC)
        fill_rect(sprite, cx - 5, 20 + bob, 4, 10, TUNIC_L)
        fill_rect(sprite, cx + 2, 20 + bob, 3, 5, GOLD)
        put_px(sprite, cx + 1, 25 + bob, GOLD)
        fill_rect(sprite, cx - 5, 28 + bob, 10, 3, BELT)
        fill_rect(sprite, cx - 5, 28 + bob, 3, 3, GOLD)

        fill_rect(sprite, cx - 5, 19 + bob, 10, 4, SCARF)
        tail_x = cx + 4
        fill_rect(sprite, tail_x, 20 + bob, 6 + scarf_out, 4, SCARF)
        fill_rect(sprite, tail_x + 3 + (1 if scarf_out > 1 else 0), 23 + bob + scarf_wave, 5, 4, SCARF_D)

        arm_swing = stride_b // 2
        fill_rect(sprite, cx - 2 + arm_swing, 21 + bob, 4, 7, TUNIC_D)
        fill_rect(sprite, cx - 2 + arm_swing, 27 + bob, 4, 3, SKIN)

        hy = 11 + head_bob
        fill_ellipse(sprite, cx, hy, 7, 7, SKIN)
        fill_rect(sprite, cx - 4, hy + 6, 5, 1, SKIN_D)
        put_px(sprite, cx - 4, hy + 3, CHEEK)
        if is_blink:
            fill_rect(sprite, cx - 5, hy + 1, 2, 1, EYE)
        else:
            fill_rect(sprite, cx - 5, hy, 2, 3, EYE)
            put_px(sprite, cx - 5, hy, rgba("#ffffff"))
        fill_ellipse(sprite, cx + 2, hy - 3, 6, 5, HAIR)
        fill_rect(sprite, cx - 6, hy - 6, 11, 4, HAIR)
        fill_rect(sprite, cx - 4, hy - 7, 7, 3, HAIR_L)
        fill_rect(sprite, cx + 3, hy - 2, 5, 6, HAIR)
        put_px(sprite, cx - 7, hy - 4, HAIR_L)

        if direction == 3:
            sprite = sprite.transpose(Image.FLIP_LEFT_RIGHT)

    return add_outline(sprite, rgba("#211612"))


def build_hero_overworld(out_path: str) -> None:
    w, h = 32, 44
    cols = 8
    sheet = Image.new("RGBA", (w * cols, h * 4), (0, 0, 0, 0))
    for d in range(4):
        for f in range(cols):
            sheet.alpha_composite(_draw_hero_frame(d, f), (f * w, d * h))
    sheet.save(out_path)
