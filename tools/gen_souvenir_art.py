"""L'île du souvenir : tuiles, arbres, phare, barque et feu, dans les couleurs de l'été d'avant."""

import math
import os

from PIL import Image

from art_common import (
    rgba, lerp_color, put_px, fill_ellipse, fill_rect,
    draw_line_px, add_outline, hash2d, strip, poly, glow_on_empty, tint_near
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


def build_tileset() -> Image.Image:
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
    return img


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


def build_trees() -> Image.Image:
    img = Image.new("RGBA", (144, 56), (0, 0, 0, 0))
    _draw_oak_tree(img, 0, 0)
    _draw_pine_tree(img, 48, 0)
    _draw_dawn_tree(img, 96, 0)
    return img


# --- Décors : phare, barque échouée, feu de la Saint-Jean ---

OUTLINE = rgba("#241914")
SHADOW = rgba("#141c22", 105)
WOOD_DD = rgba("#3d2617")
WOOD_D = rgba("#543521")
WOOD = rgba("#7a4f30")
WOOD_L = rgba("#a36f45")
WOOD_HI = rgba("#c6905e")
IRON_D = rgba("#3c404c")
IRON = rgba("#5e6472")
IRON_L = rgba("#8d95a6")
BRASS = rgba("#e8bb4a")
MOSS_D = rgba("#2f6b36")
MOSS = rgba("#4a9947")
STONE_D = rgba("#5e6068")
STONE = rgba("#8b8d94")
STONE_L = rgba("#b3b6bd")
FL_RED = rgba("#d8432a")
FL_ORANGE = rgba("#ff8f2a")
FL_YELLOW = rgba("#ffd34a")
FL_CORE = rgba("#fff6c4")
LH_DD = rgba("#3c4556")
LH_D = rgba("#57637a")
LH = rgba("#7b889e")
LH_L = rgba("#a3afc2")
LH_HI = rgba("#c4cede")
BAND = rgba("#a5564c")
BAND_D = rgba("#7a3c36")
BAND_L = rgba("#c27a6c")
WET_DD = rgba("#2a1d17")
WET_D = rgba("#3d2b21")
WET = rgba("#56402f")
WET_L = rgba("#735a43")
WET_HI = rgba("#8e7458")
SAIL = rgba("#ebdfc4")
SAIL_D = rgba("#c9b998")
SAIL_DD = rgba("#a39272")
ROPE = rgba("#b8955e")
ROPE_D = rgba("#86683c")
SAND = rgba("#e2cc96")
SAND_D = rgba("#c8ad74")
WEED = rgba("#3d6b45")
WEED_L = rgba("#5f9a5a")


def _flame(img, cx, base, height, width, phase, cols):
    """Langue de feu : profil en goutte, ondulation latérale ; cols = couleurs de l'extérieur vers le cœur."""
    for i, col in enumerate(cols):
        k = 1.0 - i * 0.24
        h = height * k
        for dy in range(int(h) + 1):
            t = dy / max(1.0, h)
            half = width * k * ((0.75 + t) if t < 0.25 else (1.0 - t) / 0.75)
            off = math.sin(phase + t * 4.0) * 1.3 * t
            y = base - dy
            for x in range(int(math.floor(cx + off - half)), int(math.ceil(cx + off + half)) + 1):
                if abs(x + 0.5 - (cx + off)) <= half + 0.2:
                    put_px(img, x, y, col)


def _campfire(frame: int) -> Image.Image:
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    ph = frame * math.pi / 2
    fill_ellipse(img, 16, 26, 14, 5, rgba("#ff9a3a", 50 + (frame % 2) * 20))
    fill_ellipse(img, 16, 26, 10, 3.5, rgba("#1a1410", 120))
    stones = [(i * math.tau / 9 + 0.3) for i in range(9)]
    back = [a for a in stones if math.sin(a) < 0]
    front = [a for a in stones if math.sin(a) >= 0]

    def stone(layer, a):
        x = 16 + math.cos(a) * 10.5
        y = 25 + math.sin(a) * 4.2
        fill_ellipse(layer, x, y, 2.6, 2.0, STONE_D)
        fill_ellipse(layer, x - 0.5, y - 0.6, 1.8, 1.2, STONE)
        put_px(layer, int(x - 1), int(y - 1), STONE_L)

    s = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    for a in back:
        stone(s, a)
    # bûches croisées, bouts calcinés et braises
    draw_line_px(s, 9, 27, 23, 22, WOOD_D, 3)
    draw_line_px(s, 9, 26, 23, 21, WOOD, 1)
    draw_line_px(s, 9, 22, 23, 27, WOOD, 3)
    draw_line_px(s, 9, 21, 23, 26, WOOD_L, 1)
    for x, y in ((9, 27), (9, 22), (23, 22), (23, 27)):
        fill_rect(s, x - 1, y - 1, 2, 2, rgba("#2a1c14"))
    for x, y in ((14, 24), (17, 25), (19, 23), (12, 23)):
        put_px(s, x, y, rgba("#ff6a2a") if (x + frame) % 2 else rgba("#ffb03a"))
    for a in front:
        stone(s, a)
    img.alpha_composite(add_outline(s, OUTLINE))

    fire = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    cols = (FL_RED, FL_ORANGE, FL_YELLOW, FL_CORE)
    sway = (0, 1, 0, -1)[frame]
    _flame(fire, 12.5 + sway * 0.5, 24, 7 + (frame % 2), 3.2, ph + 1.0, cols[:3])
    _flame(fire, 20 + sway * 0.5, 24, 8 + ((frame + 1) % 2) * 2, 3.2, ph + 2.2, cols[:3])
    _flame(fire, 16 + sway, 24, 14 + (1 if frame in (1, 2) else 0) - (1 if frame == 3 else 0), 4.6, ph, cols)
    img.alpha_composite(add_outline(fire, rgba("#6a1e12")))
    for i in range(4):
        # braises qui s'envolent
        h = hash2d(i, 7, 23)
        y = 9 - ((frame * 3 + i * 4) % 9)
        x = 12 + h % 9 + (frame + i) % 2
        put_px(img, x, y, FL_YELLOW if (i + frame) % 2 else FL_ORANGE)
    return img


def _cyl(x, x0, x1, light, mid, dark, deep):
    """Ombrage cylindrique : lumière à gauche, bord droit dans l'ombre."""
    t = (x - x0) / max(1, x1 - x0)
    if t < 0.12:
        return mid
    if t < 0.38:
        return light
    if t < 0.72:
        return mid
    if t < 0.92:
        return dark
    return deep


def _lighthouse(lit: bool) -> Image.Image:
    img = Image.new("RGBA", (64, 128), (0, 0, 0, 0))
    fill_ellipse(img, 32, 124, 29, 3.5, SHADOW)
    s = Image.new("RGBA", (64, 128), (0, 0, 0, 0))

    # Fût conique : 36 px en bas, 26 px sous la galerie
    top, bottom = 38, 112
    for y in range(top, bottom + 1):
        t = (y - top) / (bottom - top)
        half = 13 + t * 5
        x0 = int(round(32 - half))
        x1 = int(round(31 + half))
        band = 58 <= y <= 65 or 84 <= y <= 91
        for x in range(x0, x1 + 1):
            if band:
                c = _cyl(x, x0, x1, BAND_L, BAND, BAND_D, rgba("#5a2a28"))
            else:
                c = _cyl(x, x0, x1, LH_L, LH, LH_D, LH_DD)
            # assises de pierre décalées
            course = (y - top) // 6
            if not band and (y - top) % 6 == 5:
                c = lerp_color(c, LH_DD, 0.35)
            elif not band and (x + course * 4) % 9 == 0:
                c = lerp_color(c, LH_DD, 0.3)
            elif hash2d(x, y, 88) % 31 == 0:
                c = lerp_color(c, LH_HI if band is False else BAND_L, 0.3)
            put_px(s, x, y, c)
        if band and y in (58, 84):
            for x in range(x0, x1 + 1):
                put_px(s, x, y, lerp_color(s.getpixel((x, y)), rgba("#ffffff"), 0.15))

    # Soubassement large (empreinte 2x2 tuiles)
    for y in range(110, 125):
        for x in range(6, 58):
            c = _cyl(x, 6, 57, LH_L, LH, LH_D, LH_DD)
            if y in (110, 111):
                c = LH_HI if x < 40 else LH_L
            elif (y - 112) % 5 == 4:
                c = lerp_color(c, LH_DD, 0.4)
            elif (x + ((y - 112) // 5) * 5) % 10 == 0:
                c = lerp_color(c, LH_DD, 0.35)
            put_px(s, x, y, c)
    for x in range(6, 58):
        if hash2d(x, 5, 41) % 3 == 0:
            put_px(s, x, 124, MOSS_D)
            put_px(s, x, 123, MOSS)

    # Porte en bois cintrée
    fill_rect(s, 26, 103, 12, 22, LH_DD)
    fill_ellipse(s, 32, 104, 6, 4, LH_DD)
    fill_rect(s, 27, 104, 10, 21, WOOD_D)
    fill_ellipse(s, 32, 104.5, 5, 3.5, WOOD_D)
    for x in (29, 32, 35):
        fill_rect(s, x, 102, 1, 23, WOOD_DD)
    fill_rect(s, 27, 108, 10, 1, IRON)
    fill_rect(s, 27, 118, 10, 1, IRON)
    put_px(s, 35, 113, BRASS)
    fill_rect(s, 25, 124, 14, 1, LH_HI)

    # Fenêtres du fût
    win = rgba("#ffd76a") if lit else rgba("#232a3a")
    win_hi = rgba("#fff6d0") if lit else rgba("#3d4860")
    for wy in (47, 72, 96):
        fill_rect(s, 30, wy, 4, 6, LH_DD)
        fill_rect(s, 31, wy + 1, 2, 5, win)
        put_px(s, 31, wy + 1, win_hi)
        fill_rect(s, 30, wy + 6, 4, 1, LH_L)

    # Galerie : plancher en surplomb + garde-corps
    fill_rect(s, 13, 34, 38, 4, LH_L)
    fill_rect(s, 13, 34, 38, 1, LH_HI)
    fill_rect(s, 14, 38, 36, 2, LH_DD)
    for x in range(14, 50, 4):
        fill_rect(s, x, 28, 1, 6, IRON_D)
    fill_rect(s, 13, 28, 38, 1, IRON)

    # Lanterne (salle de la lampe) et vitres
    fill_rect(s, 21, 15, 22, 19, IRON_D)
    for x in range(22, 42):
        for y in range(16, 33):
            if lit:
                d = math.hypot((x - 31.5) / 9.0, (y - 24) / 8.0)
                c = lerp_color(rgba("#fffbe8"), rgba("#ffb43a"), min(1.0, d * 1.1))
            else:
                c = rgba("#1f2636") if (x + y) % 7 else rgba("#2c3549")
                if x - y in (6, 7, 14):
                    c = rgba("#4a5670")
            put_px(s, x, y, c)
    for x in (26, 31, 36):
        fill_rect(s, x, 16, 1, 17, IRON_D)
    fill_rect(s, 21, 24, 22, 1, IRON_D)
    if lit:
        fill_ellipse(s, 31.5, 24, 3, 3, rgba("#ffffff"))

    # Toit en coupole rouge + boule d'aération
    for y in range(5, 16):
        t = (y - 5) / 10.0
        half = 3 + math.sqrt(t) * 10
        x0 = int(round(32 - half))
        x1 = int(round(31 + half))
        for x in range(x0, x1 + 1):
            put_px(s, x, y, _cyl(x, x0, x1, BAND_L, BAND, BAND_D, rgba("#5a2a28")))
    fill_rect(s, 19, 15, 26, 1, BAND_D)
    fill_ellipse(s, 32, 3.5, 2.5, 2.5, IRON)
    put_px(s, 31, 2, IRON_L)

    if lit:
        tint_near(s, 32, 24, 24, rgba("#ffcf6a"), 0.55)
        for wy in (47, 72, 96):
            tint_near(s, 32, wy + 3, 5, rgba("#ffcf6a"), 0.35)
    img.alpha_composite(add_outline(s, rgba("#1c2029")))

    if lit:
        # faisceaux horizontaux qui débordent de la lanterne + halo
        glow_on_empty(img, 32, 24, 26, 14, rgba("#ffd36a"), 140)
        for x in range(64):
            dist = max(0, abs(x - 31.5) - 10)
            if dist <= 0:
                continue
            hh = 2.5 + dist * 0.33  # le faisceau s'évase en s'éloignant de la lampe
            for y in range(int(24 - hh - 1), int(24 + hh + 2)):
                if img.getpixel((x, y))[3] > 0:
                    continue
                edge = abs(y + 0.5 - 24) / hh
                if edge < 1.0:
                    a = int(170 * (1.0 - dist / 24.0) * (1.0 - edge ** 2))
                    if a > 8:
                        img.putpixel((x, y), (255, 238, 176, a))
    return img


def _sand_mound(img, cx, cy, rx, ry):
    fill_ellipse(img, cx, cy, rx, ry, SAND_D)
    fill_ellipse(img, cx - 1, cy - 1, rx - 2, ry - 1, SAND)
    for i in range(int(rx)):
        h = hash2d(i, int(cx), 3)
        put_px(img, int(cx - rx + 2 + h % int(rx * 2 - 3)), int(cy - ry / 2 + (h >> 5) % max(1, int(ry))), SAND_D)


def _wreck_hull() -> Image.Image:
    img = Image.new("RGBA", (64, 48), (0, 0, 0, 0))
    fill_ellipse(img, 31, 44, 29, 3, SHADOW)
    s = Image.new("RGBA", (64, 48), (0, 0, 0, 0))
    # coque couchée : bordé courbe, extrémité gauche en pointe, côté droit arraché
    for x in range(4, 56):
        t = (x - 4) / 51.0
        ytop = int(round(26 - math.sin(t * math.pi * 0.9 + 0.2) * 13))
        ybot = int(round(43 - (1 - t) * 4 + math.sin(t * 3.0) * 1))
        if x > 46:
            ytop += (hash2d(x, 1, 7) % 7)  # planches cassées de longueurs inégales
        for y in range(ytop, ybot + 1):
            plank = (y - ytop) // 4
            c = (WET, WET_L, WET_D)[plank % 3]
            if (y - ytop) % 4 == 3:
                c = WET_DD
            if y == ytop:
                c = WET_HI
            put_px(s, x, y, c)
    # membrures qui dépassent de la cassure
    for x0, y0, y1 in ((47, 18, 34), (51, 22, 36), (55, 26, 38)):
        draw_line_px(s, x0, y1, x0 + 2, y0, WET_L, 2)
        put_px(s, x0 + 2, y0 - 1, WET_HI)
    # bastingage + clous rouillés + bernacles
    draw_line_px(s, 6, 22, 40, 12, WET_DD, 2)
    for x in range(8, 44, 6):
        put_px(s, x, 30 + (x % 3), rgba("#8a5a3a"))
    for x, y in ((12, 36), (14, 37), (30, 38), (31, 37), (22, 40)):
        put_px(s, x, y, rgba("#cfd2cc"))
    # hublot
    fill_ellipse(s, 27, 25, 2.5, 2.5, IRON_D)
    fill_ellipse(s, 27, 25, 1.5, 1.5, rgba("#1a2430"))
    # algues
    for x in range(10, 50, 5):
        h = 2 + hash2d(x, 2, 9) % 4
        draw_line_px(s, x, 41, x + 1, 41 - h, WEED)
        put_px(s, x + 1, 41 - h, WEED_L)
    _sand_mound(s, 32, 43, 30, 4)
    img.alpha_composite(add_outline(s, OUTLINE))
    return img


def _wreck_mast() -> Image.Image:
    img = Image.new("RGBA", (64, 48), (0, 0, 0, 0))
    fill_ellipse(img, 32, 43, 29, 3, SHADOW)
    s = Image.new("RGBA", (64, 48), (0, 0, 0, 0))
    _sand_mound(s, 32, 42, 29, 3.5)
    # voile déchirée étalée sur le sable : bords en dents de scie, plis ondulés, trou
    outline_pts = []
    for i in range(13):
        x = 9 + i * 3.6
        outline_pts.append((x, 21 + abs(i - 6) * 0.9 - (2 if i % 3 == 1 else 0)))
    for i in range(13):
        x = 52 - i * 3.6
        outline_pts.append((x, 41 - (i % 2) * 3 - (2 if i in (4, 9) else 0)))
    poly(s, outline_pts, SAIL)
    for y in range(18, 44):
        for x in range(8, 56):
            if s.getpixel((x, y)) == SAIL:
                fold = math.sin(x * 0.42 + y * 0.12)
                if fold > 0.72:
                    put_px(s, x, y, SAIL_D)
                elif fold < -0.85:
                    put_px(s, x, y, rgba("#f7efd9"))
                elif x > 42 and (x + y) % 2 == 0:
                    put_px(s, x, y, SAIL_D)
    # bandes rouges délavées par le soleil : on lit tout de suite « voile »
    for y in range(18, 44):
        for x in range(8, 56):
            c = s.getpixel((x, y))
            if c[3] and c != SAIL_DD and 9 <= (x - y * 0.5) % 18 <= 13:
                put_px(s, x, y, lerp_color(c, rgba("#c2614e"), 0.45))
    for x0, y0 in ((15, 24), (27, 21), (40, 23)):
        for k in range(14):
            put_px(s, x0 + int(math.sin(k * 0.5) * 1.5), y0 + k, SAIL_DD)
    fill_ellipse(s, 22, 33, 3.5, 2.2, rgba("#8a7a5e"))
    fill_ellipse(s, 22, 33.5, 2.5, 1.3, SAND_D)
    for x, y in ((18, 32), (26, 33), (22, 30)):
        put_px(s, x, y, SAIL_DD)
    # mât couché, cassé net à droite (échardes)
    draw_line_px(s, 4, 37, 56, 27, WET_D, 5)
    draw_line_px(s, 4, 35, 56, 25, WET_L, 1)
    draw_line_px(s, 4, 36, 56, 26, WET, 1)
    for x, y in ((14, 35), (30, 32), (44, 29)):
        draw_line_px(s, x, y - 2, x, y + 2, IRON_D, 1)
    for i, (x, y) in enumerate(((57, 22), (59, 25), (58, 28), (60, 27))):
        draw_line_px(s, 55, 26 if i % 2 else 28, x, y, WET_HI if i % 2 else WET_L)
    # vergue en travers + cordages
    draw_line_px(s, 18, 22, 26, 44, WET_D, 3)
    draw_line_px(s, 17, 22, 25, 44, WET_L, 1)
    for pts in (((26, 31), (34, 36), (42, 34), (48, 39)), ((12, 33), (8, 38), (12, 42))):
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            draw_line_px(s, xa, ya, xb, yb, ROPE)
    img.alpha_composite(add_outline(s, OUTLINE))
    return img


def _crate(s, x, y, w, h):
    fill_rect(s, x, y, w, h, WOOD)
    fill_rect(s, x, y, w, 2, WOOD_L)
    fill_rect(s, x, y, 2, h, WOOD_L)
    fill_rect(s, x + w - 2, y, 2, h, WOOD_D)
    fill_rect(s, x, y + h - 2, w, 2, WOOD_D)
    draw_line_px(s, x + 2, y + 2, x + w - 3, y + h - 3, WOOD_D, 2)
    for yy in range(y + 4, y + h - 2, 4):
        fill_rect(s, x + 2, yy, w - 4, 1, lerp_color(WOOD, WOOD_D, 0.5))


def _wreck_cargo() -> Image.Image:
    img = Image.new("RGBA", (64, 48), (0, 0, 0, 0))
    fill_ellipse(img, 32, 43, 28, 3, SHADOW)
    s = Image.new("RGBA", (64, 48), (0, 0, 0, 0))
    _sand_mound(s, 32, 43, 28, 3)
    _crate(s, 4, 25, 16, 15)
    # planche arrachée posée contre la grande caisse
    draw_line_px(s, 19, 41, 25, 27, WET_L, 2)
    draw_line_px(s, 20, 41, 26, 27, WET_D)
    # tonneau debout, ventru, cerclé de fer
    for y in range(22, 42):
        t = (y - 22) / 19.0
        half = 6 + math.sin(t * math.pi) * 1.6
        x0, x1 = int(round(34 - half)), int(round(33 + half))
        for x in range(x0, x1 + 1):
            c = WOOD_L if x <= x0 + 1 else (WOOD_D if x >= x1 - 1 else WOOD)
            if (x - x0) % 3 == 2 and x0 + 1 < x < x1 - 1:
                c = lerp_color(c, WOOD_D, 0.5)
            put_px(s, x, y, c)
    for y in (25, 37):
        fill_rect(s, 26, y, 16, 2, IRON)
        fill_rect(s, 26, y, 16, 1, IRON_L)
    fill_ellipse(s, 34, 22.5, 6, 2, WOOD_HI)
    fill_ellipse(s, 34, 22.5, 4.5, 1.2, WOOD_L)
    # petite caisse à droite + rouleau de corde au premier plan
    _crate(s, 44, 31, 12, 10)
    for i in range(3):
        rx, ry = 6 - i * 1.8, 2.6 - i * 0.7
        fill_ellipse(s, 15, 43, rx, ry, ROPE_D)
        fill_ellipse(s, 15, 42.6, rx - 0.8, ry - 0.6, ROPE)
    put_px(s, 15, 43, ROPE_D)
    draw_line_px(s, 20, 44, 27, 45, ROPE)
    draw_line_px(s, 27, 45, 31, 44, ROPE_D)
    img.alpha_composite(add_outline(s, OUTLINE))
    return img


def build_all(root: str) -> None:
    """Écrit les tuiles et les décors de la carte « souvenir »."""
    images = {
        "tilesets/souvenir": build_tileset(),
        "tilesets/souvenir_trees": build_trees(),
        "props/campfire": strip([_campfire(f) for f in range(4)], 32, 32),
        "props/lighthouse": strip([_lighthouse(False), _lighthouse(True)], 64, 128),
        "props/wreck": strip([_wreck_hull(), _wreck_mast(), _wreck_cargo()], 64, 48),
    }
    for name, image in images.items():
        image.save(os.path.join(root, "assets", name + ".png"))


if __name__ == "__main__":
    build_all(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
