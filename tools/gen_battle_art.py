"""Génération des sprites de combat Final Fantasy (vue de côté), ennemis, décors et VFX."""

from PIL import Image
import math
from art_common import (
    rgba, lerp_color, put_px, fill_ellipse, fill_rect,
    draw_line_px, add_outline, hash2d
)


def _draw_hero_battle_frame(pose: int) -> Image.Image:
    w, h = 64, 56
    s = Image.new("RGBA", (w, h), (0, 0, 0, 0))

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
    GOLD = rgba("#f4cc5e")
    PANTS = rgba("#31364a")
    BOOT = rgba("#4d3121")
    BOOT_L = rgba("#704b33")
    STEEL = rgba("#dce6f2")
    STEEL_D = rgba("#91a2bd")
    HILT = rgba("#cfa042")
    EYE = rgba("#1e1513")

    cx = 35
    by = 48
    bob = 1 if pose == 1 else (-1 if pose == 2 else 0)
    lean = -3 if pose == 2 else (-5 if pose == 4 else (4 if pose == 6 else 0))

    if pose == 2:
        draw_line_px(s, cx + 2, by - 12, cx + 10, by - 3, PANTS, 4)
        fill_rect(s, cx + 7, by - 4, 6, 4, BOOT)
        draw_line_px(s, cx - 3, by - 12, cx - 10, by - 2, PANTS, 4)
        fill_rect(s, cx - 13, by - 3, 6, 4, BOOT_L)
    elif pose == 4:
        draw_line_px(s, cx + 3, by - 12, cx + 11, by - 2, PANTS, 4)
        fill_rect(s, cx + 8, by - 4, 6, 4, BOOT)
        draw_line_px(s, cx - 5, by - 12, cx - 13, by - 2, PANTS, 4)
        fill_rect(s, cx - 16, by - 4, 7, 4, BOOT_L)
    elif pose == 6:
        draw_line_px(s, cx + 2, by - 12, cx + 7, by - 2, PANTS, 4)
        fill_rect(s, cx + 4, by - 4, 6, 4, BOOT)
        draw_line_px(s, cx - 4, by - 12, cx - 8, by - 2, PANTS, 4)
        fill_rect(s, cx - 10, by - 4, 6, 4, BOOT_L)
    else:
        draw_line_px(s, cx + 2, by - 13 + bob, cx + 6, by - 2, PANTS, 4)
        fill_rect(s, cx + 3, by - 4, 6, 4, BOOT)
        draw_line_px(s, cx - 4, by - 13 + bob, cx - 8, by - 2, PANTS, 4)
        fill_rect(s, cx - 11, by - 4, 6, 4, BOOT_L)

    tx = cx + lean
    ty = by - 24 + bob

    scarf_lift = -2 if pose in (2, 4) else (2 if pose == 1 else 0)
    draw_line_px(s, tx + 3, ty + 2, tx + 16, ty + 4 + scarf_lift, SCARF, 4)
    draw_line_px(s, tx + 11, ty + 4 + scarf_lift, tx + 21, ty + 8 + scarf_lift, SCARF_D, 3)
    draw_line_px(s, tx + 4, ty + 1, tx + 14, ty + 2 + scarf_lift, SCARF_L, 1)

    fill_rect(s, tx - 5, ty, 11, 13, TUNIC)
    fill_rect(s, tx - 5, ty, 4, 11, TUNIC_L)
    fill_rect(s, tx + 3, ty + 1, 3, 11, TUNIC_D)
    fill_rect(s, tx - 2, ty, 6, 4, STEEL_D)
    fill_rect(s, tx - 1, ty, 4, 2, STEEL)
    fill_rect(s, tx - 5, ty + 9, 11, 3, BELT)
    fill_rect(s, tx - 5, ty + 9, 3, 3, GOLD)
    fill_rect(s, tx - 1, ty + 3, 3, 5, TUNIC_D)
    put_px(s, tx, ty + 3, GOLD)
    put_px(s, tx - 1, ty + 4, GOLD)
    put_px(s, tx + 1, ty + 4, GOLD)
    put_px(s, tx, ty + 5, GOLD)
    fill_rect(s, tx + 3, ty + 1, 3, 4, STEEL_D)
    put_px(s, tx + 4, ty + 2, STEEL)
    fill_rect(s, tx - 6, ty - 2, 12, 4, SCARF)
    fill_rect(s, tx - 5, ty - 2, 9, 2, SCARF_L)

    hx = tx - 1
    hy = ty - 9
    fill_ellipse(s, hx, hy, 7, 7, SKIN)
    fill_rect(s, hx - 4, hy + 6, 6, 1, SKIN_D)
    put_px(s, hx - 4, hy + 3, CHEEK)
    if pose == 6:
        draw_line_px(s, hx - 5, hy - 1, hx - 3, hy + 1, EYE)
        draw_line_px(s, hx - 5, hy + 1, hx - 3, hy - 1, EYE)
    else:
        fill_rect(s, hx - 5, hy - 1, 2, 3, EYE)
        put_px(s, hx - 5, hy - 1, rgba("#ffffff"))
    fill_ellipse(s, hx + 2, hy - 3, 6, 5, HAIR)
    fill_rect(s, hx - 6, hy - 6, 11, 4, HAIR)
    fill_rect(s, hx - 4, hy - 7, 7, 3, HAIR_L)
    fill_rect(s, hx + 3, hy - 2, 5, 6, HAIR)
    draw_line_px(s, hx - 6, hy - 5, hx - 9, hy - 7, HAIR_L)
    draw_line_px(s, hx + 5, hy - 4, hx + 9, hy - 6, HAIR)

    if pose in (0, 1):
        fill_rect(s, tx - 4, ty + 3, 6, 4, TUNIC_D)
        fill_rect(s, tx - 7, ty + 4, 3, 3, SKIN)
        draw_line_px(s, tx - 7, ty + 4, tx - 19, ty - 10, STEEL, 2)
        draw_line_px(s, tx - 8, ty + 4, tx - 20, ty - 9, STEEL_D, 1)
        draw_line_px(s, tx - 9, ty + 2, tx - 5, ty + 6, HILT, 2)
        put_px(s, tx - 20, ty - 10, rgba("#ffffff"))
    elif pose == 2:
        fill_rect(s, tx + 1, ty + 4, 6, 4, TUNIC_D)
        fill_rect(s, tx + 6, ty + 5, 3, 3, SKIN)
        draw_line_px(s, tx + 8, ty + 5, tx + 21, ty - 1, STEEL, 2)
        draw_line_px(s, tx + 6, ty + 3, tx + 9, ty + 7, HILT, 2)
    elif pose == 3:
        fill_rect(s, tx - 4, ty - 3, 4, 6, TUNIC_D)
        fill_rect(s, tx - 4, ty - 5, 3, 3, SKIN)
        draw_line_px(s, tx - 3, ty - 6, tx + 4, ty - 20, STEEL, 2)
        draw_line_px(s, tx - 6, ty - 6, tx - 1, ty - 6, HILT, 2)
    elif pose == 4:
        fill_rect(s, tx - 9, ty + 2, 7, 4, TUNIC_D)
        fill_rect(s, tx - 11, ty + 2, 3, 3, SKIN)
        draw_line_px(s, tx - 12, ty + 3, tx - 27, ty + 4, STEEL, 2)
        draw_line_px(s, tx - 12, ty + 4, tx - 26, ty + 5, STEEL_D, 1)
        draw_line_px(s, tx - 12, ty + 1, tx - 12, ty + 6, HILT, 2)
        draw_line_px(s, tx - 22, ty - 10, tx - 28, ty + 4, rgba("#fff9d6", 230), 2)
        draw_line_px(s, tx - 28, ty + 4, tx - 20, ty + 14, rgba("#b8e6ff", 190), 2)
    elif pose == 5:
        fill_rect(s, tx - 7, ty - 3, 4, 6, TUNIC_D)
        fill_rect(s, tx - 8, ty - 5, 3, 3, SKIN)
        fill_ellipse(s, tx - 7, ty - 8, 3, 3, rgba("#9cf7b8", 220))
        put_px(s, tx - 7, ty - 8, rgba("#ffffff"))
        draw_line_px(s, tx + 2, ty + 5, tx + 11, ty + 14, STEEL, 2)
    elif pose == 6:
        fill_rect(s, tx - 6, ty + 2, 5, 5, TUNIC_D)
        draw_line_px(s, tx - 6, ty + 2, tx - 12, ty + 12, STEEL, 2)
    else:
        fill_rect(s, tx - 5, ty - 4, 4, 7, TUNIC_D)
        fill_rect(s, tx - 5, ty - 6, 3, 3, SKIN)
        draw_line_px(s, tx - 4, ty - 7, tx - 4, ty - 22, STEEL, 2)
        draw_line_px(s, tx - 7, ty - 7, tx - 1, ty - 7, HILT, 2)
        put_px(s, tx - 4, ty - 23, rgba("#ffffff"))
        put_px(s, tx - 6, ty - 21, GOLD)
        put_px(s, tx - 2, ty - 21, GOLD)

    return add_outline(s, rgba("#1e1512"))


def build_hero_battle(out_path: str) -> None:
    w, h = 64, 56
    sheet = Image.new("RGBA", (w * 8, h), (0, 0, 0, 0))
    for i in range(8):
        sheet.alpha_composite(_draw_hero_battle_frame(i), (i * w, 0))
    sheet.save(out_path)


def _gobelin_frame(frame: int) -> Image.Image:
    s = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    GREEN = rgba("#5ca347")
    GREEN_D = rgba("#3b7330")
    GREEN_L = rgba("#88cf63")
    LEATHER = rgba("#7d4f2e")
    LEATHER_D = rgba("#54331d")
    CLOTH = rgba("#a64c3a")
    STEEL = rgba("#d2dbe8")
    BONE = rgba("#ebe0c5")

    bob = 2 if frame == 1 else (-2 if frame == 2 else 0)
    dx = 5 if frame == 2 else (-4 if frame == 3 else 0)
    cx, by = 29 + dx, 55

    draw_line_px(s, cx - 5, by - 13 + bob, cx - 8, by - 3, GREEN_D, 4)
    draw_line_px(s, cx + 3, by - 13 + bob, cx + 6, by - 3, GREEN, 4)
    fill_rect(s, cx - 10, by - 4, 7, 4, LEATHER_D)
    fill_rect(s, cx + 4, by - 4, 8, 4, LEATHER)

    ty = by - 25 + bob
    fill_ellipse(s, cx - 1, ty + 6, 10, 9, CLOTH)
    fill_rect(s, cx - 8, ty + 9, 15, 4, LEATHER_D)
    fill_rect(s, cx - 4, ty + 1, 9, 8, LEATHER)

    hx, hy = cx + 4, ty - 6
    draw_line_px(s, hx - 5, hy - 1, hx - 21, hy - 9, GREEN_D, 4)
    draw_line_px(s, hx - 6, hy - 2, hx - 19, hy - 8, GREEN, 2)
    draw_line_px(s, hx - 1, hy - 4, hx - 13, hy - 14, GREEN, 3)

    fill_ellipse(s, hx, hy, 8, 7, GREEN)
    fill_ellipse(s, hx - 1, hy - 3, 6, 4, GREEN_L)
    fill_ellipse(s, hx - 3, hy - 5, 7, 3, GREEN_D)
    draw_line_px(s, hx + 6, hy - 1, hx + 14, hy + 1, GREEN, 3)
    fill_rect(s, hx + 4, hy + 4, 6, 3, GREEN_D)
    fill_rect(s, hx + 2, hy - 3, 4, 3, rgba("#ffe45e"))
    put_px(s, hx + 4, hy - 2, rgba("#a61e1e"))
    put_px(s, hx + 7, hy + 3, BONE)
    put_px(s, hx + 10, hy + 2, BONE)

    fill_ellipse(s, cx - 9, ty + 6, 6, 7, LEATHER_D)
    fill_ellipse(s, cx - 9, ty + 6, 4, 5, LEATHER)
    put_px(s, cx - 9, ty + 6, rgba("#d9be78"))
    if frame == 2:
        draw_line_px(s, cx + 7, ty + 4, cx + 24, ty, STEEL, 3)
        draw_line_px(s, cx + 19, ty - 1, cx + 25, ty - 3, STEEL, 2)
        draw_line_px(s, cx + 5, ty + 2, cx + 7, ty + 7, BONE, 2)
    else:
        draw_line_px(s, cx + 7, ty + 5, cx + 19, ty - 6, STEEL, 3)
        draw_line_px(s, cx + 16, ty - 4, cx + 21, ty - 9, STEEL, 2)
        draw_line_px(s, cx + 5, ty + 3, cx + 9, ty + 7, BONE, 2)

    return add_outline(s, rgba("#1e1a16"))


def _slime_frame(frame: int) -> Image.Image:
    s = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    AMB_D = rgba("#a8651e")
    AMB_M = rgba("#e0982b")
    AMB_L = rgba("#ffd257")
    CORE = rgba("#fff6a8")
    MOSS = rgba("#4da64c")
    MOSS_L = rgba("#83d46d")

    rx = 18 if frame == 0 else (22 if frame == 1 else (15 if frame == 2 else 23))
    ry = 16 if frame == 0 else (12 if frame == 1 else (20 if frame == 2 else 10))
    dx = 6 if frame == 2 else (-4 if frame == 3 else 0)
    cx, cy = 32 + dx, 53 - ry

    fill_ellipse(s, cx, cy, rx, ry, AMB_D)
    fill_ellipse(s, cx - 1, cy - 2, rx - 2, ry - 2, AMB_M)
    fill_ellipse(s, cx - 3, cy - 4, rx - 6, ry - 5, AMB_L)
    fill_ellipse(s, cx, cy + 1, 5, 5, CORE)
    fill_ellipse(s, cx - rx // 2, cy - ry // 2 + 2, 4, 2, rgba("#ffffff", 220))
    fill_ellipse(s, cx - 2, cy - ry + 2, 9, 4, MOSS)
    fill_ellipse(s, cx - 3, cy - ry + 1, 5, 2, MOSS_L)
    fill_rect(s, cx + 3, cy - 2, 3, 5, rgba("#2c1810"))
    fill_rect(s, cx + 10, cy - 2, 3, 5, rgba("#2c1810"))
    put_px(s, cx + 4, cy - 1, rgba("#ff6e4a"))
    put_px(s, cx + 11, cy - 1, rgba("#ff6e4a"))
    return add_outline(s, rgba("#261910"))


def _loup_frame(frame: int) -> Image.Image:
    s = Image.new("RGBA", (72, 64), (0, 0, 0, 0))
    FUR = rgba("#929aa8")
    FUR_D = rgba("#5e6573")
    FUR_L = rgba("#c5cddb")
    BELLY = rgba("#d9e0eb")
    EYE = rgba("#ffcf4d")
    FANG = rgba("#ffffff")

    bob = 1 if frame == 1 else (-3 if frame == 2 else 0)
    dx = 6 if frame == 2 else (-4 if frame == 3 else 0)
    cx, by = 34 + dx, 54

    draw_line_px(s, cx - 14, by - 19 + bob, cx - 27, by - 27 + bob, FUR_D, 5)
    draw_line_px(s, cx - 16, by - 20 + bob, cx - 25, by - 26 + bob, FUR_L, 2)

    stride = 4 if frame == 2 else (1 if frame == 1 else 0)
    draw_line_px(s, cx - 11, by - 14 + bob, cx - 14 - stride, by - 2, FUR_D, 4)
    draw_line_px(s, cx - 6, by - 14 + bob, cx - 7, by - 1, FUR, 4)
    draw_line_px(s, cx + 7, by - 14 + bob, cx + 11 + stride, by - 2, FUR_D, 4)
    draw_line_px(s, cx + 10, by - 14 + bob, cx + 13 + stride, by - 1, FUR, 4)

    fill_ellipse(s, cx, by - 19 + bob, 16, 10, FUR)
    fill_ellipse(s, cx + 1, by - 15 + bob, 11, 5, BELLY)
    fill_ellipse(s, cx + 10, by - 22 + bob, 9, 8, FUR_L)
    draw_line_px(s, cx + 2, by - 28 + bob, cx - 2, by - 32 + bob, FUR_L, 2)
    draw_line_px(s, cx + 6, by - 29 + bob, cx + 3, by - 33 + bob, FUR_L, 2)

    hx, hy = cx + 14, by - 28 + bob
    draw_line_px(s, hx - 5, hy - 5, hx - 8, hy - 14, FUR_D, 4)
    draw_line_px(s, hx, hy - 6, hx + 1, hy - 15, FUR, 4)
    fill_ellipse(s, hx, hy, 9, 8, FUR)
    fill_rect(s, hx + 6, hy - 2, 10, 6, FUR)
    fill_rect(s, hx + 7, hy + 2, 8, 3, BELLY)
    put_px(s, hx + 15, hy - 2, rgba("#1e1a20"))
    put_px(s, hx + 15, hy - 1, rgba("#1e1a20"))
    if frame == 2:
        fill_rect(s, hx + 7, hy + 3, 7, 3, rgba("#8c2a32"))
        put_px(s, hx + 11, hy + 2, FANG)
        put_px(s, hx + 13, hy + 2, FANG)
    else:
        put_px(s, hx + 12, hy + 3, FANG)
    fill_rect(s, hx + 2, hy - 3, 4, 3, EYE)
    put_px(s, hx + 4, hy - 2, rgba("#2a160c"))

    return add_outline(s, rgba("#1d1e26"))


def _corbeau_frame(frame: int) -> Image.Image:
    s = Image.new("RGBA", (72, 64), (0, 0, 0, 0))
    PLUME = rgba("#3d3763")
    PLUME_D = rgba("#231f3b")
    PLUME_L = rgba("#69609e")
    TIP = rgba("#9c5cc9")
    BEAK = rgba("#f2c14e")
    EYE = rgba("#70f2ff")

    hover = -4 if frame == 1 else (-2 if frame == 2 else 0)
    dx = 6 if frame == 2 else (-4 if frame == 3 else 0)
    cx, cy = 34 + dx, 30 + hover

    wing_up = -10 if frame == 1 else (5 if frame == 2 else -4)
    for ox, oy in [(-18, -12), (-23, -8), (-20, -4)]:
        draw_line_px(s, cx - 3, cy - 2, cx + ox, cy + oy + wing_up, PLUME_D, 4)
        put_px(s, cx + ox, cy + oy + wing_up, TIP)

    for qy in [13, 16, 19]:
        draw_line_px(s, cx - 7, cy + 6, cx - 22, cy + qy, PLUME_D, 3)
        put_px(s, cx - 22, cy + qy, TIP)

    fill_ellipse(s, cx, cy + 2, 11, 10, PLUME)
    fill_ellipse(s, cx + 2, cy, 8, 7, PLUME_L)

    draw_line_px(s, cx + 2, cy + 11, cx + 6, cy + 19, BEAK, 2)
    draw_line_px(s, cx + 6, cy + 19, cx + 9, cy + 20, BEAK, 1)
    draw_line_px(s, cx - 3, cy + 11, cx - 1, cy + 19, BEAK, 2)

    hx, hy = cx + 8, cy - 7
    fill_ellipse(s, hx, hy, 8, 7, PLUME)
    draw_line_px(s, hx - 4, hy - 5, hx - 10, hy - 8, PLUME_L, 2)
    draw_line_px(s, hx + 6, hy - 1, hx + 18, hy + 2, BEAK, 4)
    draw_line_px(s, hx + 8, hy + 2, hx + 15, hy + 4, rgba("#b88228"), 2)
    fill_rect(s, hx + 2, hy - 3, 4, 3, EYE)
    put_px(s, hx + 4, hy - 2, rgba("#ffffff"))

    for oy in [4, 8, 12]:
        draw_line_px(s, cx - 2, cy + 1, cx - 21, cy + oy + wing_up // 2, PLUME_L, 4)
        draw_line_px(s, cx - 16, cy + oy - 1 + wing_up // 2, cx - 23, cy + oy + 1 + wing_up // 2, TIP, 2)

    return add_outline(s, rgba("#151221"))


def _golem_frame(frame: int) -> Image.Image:
    s = Image.new("RGBA", (72, 72), (0, 0, 0, 0))
    STONE = rgba("#7d7873")
    STONE_D = rgba("#4d4946")
    STONE_L = rgba("#b0a9a0")
    BARK = rgba("#6b4930")
    MOSS = rgba("#4a9947")
    MOSS_L = rgba("#83d46d")
    RUNE = rgba("#ffba3b")
    CORE = rgba("#fff6b3")

    bob = 2 if frame == 1 else (-2 if frame == 2 else 0)
    dx = 5 if frame == 2 else (-4 if frame == 3 else 0)
    cx, by = 33 + dx, 64

    fill_rect(s, cx - 13, by - 15, 10, 15, STONE_D)
    fill_rect(s, cx - 12, by - 14, 6, 12, STONE)
    fill_rect(s, cx + 3, by - 15, 10, 15, STONE)
    fill_rect(s, cx + 4, by - 14, 6, 12, STONE_L)

    ty = by - 40 + bob
    fill_rect(s, cx - 14, ty + 4, 28, 18, STONE_D)
    fill_rect(s, cx - 12, ty + 3, 24, 15, STONE)
    fill_rect(s, cx - 10, ty + 18, 20, 7, BARK)
    fill_rect(s, cx - 7, ty - 7, 16, 11, STONE)
    fill_rect(s, cx - 6, ty - 6, 13, 4, STONE_L)
    fill_rect(s, cx + 1, ty - 2, 8, 4, rgba("#261e1a"))
    fill_rect(s, cx + 3, ty - 1, 5, 2, RUNE)
    put_px(s, cx + 6, ty - 1, CORE)
    fill_ellipse(s, cx - 10, ty + 3, 6, 3, MOSS)
    fill_ellipse(s, cx - 1, ty - 8, 6, 3, MOSS_L)
    fill_ellipse(s, cx + 11, ty + 3, 5, 3, MOSS_L)
    fill_ellipse(s, cx + 3, ty + 11, 5, 4, rgba("#2e2620"))
    fill_ellipse(s, cx + 3, ty + 11, 3, 2, RUNE)
    put_px(s, cx + 4, ty + 11, CORE)

    fill_rect(s, cx - 20, ty + 6, 7, 18, STONE_D)
    fill_rect(s, cx - 21, ty + 20, 9, 9, STONE)
    fx = cx + 15 + (7 if frame == 2 else 0)
    fy = ty + 8 + (4 if frame == 2 else 0)
    fill_rect(s, fx - 3, fy, 9, 13, STONE)
    fill_rect(s, fx - 4, fy + 10, 12, 11, STONE_L)
    fill_rect(s, fx - 2, fy + 12, 9, 8, STONE)
    fill_ellipse(s, fx + 1, fy + 9, 5, 2, MOSS)

    return add_outline(s, rgba("#211e1c"))


def _spectre_frame(frame: int) -> Image.Image:
    s = Image.new("RGBA", (64, 72), (0, 0, 0, 0))
    ROBE_D = rgba("#37215e")
    ROBE = rgba("#5f3d99")
    ROBE_L = rgba("#8d68cc")
    GOLD = rgba("#f2c85b")
    GOLD_D = rgba("#b8892c")
    GLOW = rgba("#80f2ff")

    hover = int(round(math.sin(frame * 1.5) * 3))
    dx = 5 if frame == 2 else (-4 if frame == 3 else 0)
    cx, cy = 29 + dx, 37 + hover

    for i in range(-2, 3):
        bx = cx + i * 5
        draw_line_px(s, bx, cy + 8, bx - 3, cy + 25 + (i % 2) * 3, ROBE_D, 4)
        draw_line_px(s, bx, cy + 8, bx - 1, cy + 19, ROBE, 2)

    fill_ellipse(s, cx, cy + 2, 12, 13, ROBE)
    fill_ellipse(s, cx + 2, cy, 8, 9, ROBE_L)
    fill_rect(s, cx - 10, cy - 7, 20, 4, GOLD_D)
    fill_rect(s, cx - 8, cy - 8, 16, 3, GOLD)

    draw_line_px(s, cx + 1, cy - 19, cx - 14, cy - 27, ROBE_D, 6)
    draw_line_px(s, cx + 1, cy - 20, cx - 12, cy - 26, ROBE, 4)
    fill_ellipse(s, cx + 2, cy - 15, 10, 10, ROBE)
    fill_ellipse(s, cx, cy - 17, 7, 7, ROBE_L)
    fill_ellipse(s, cx + 6, cy - 14, 5, 6, rgba("#150d26"))
    fill_rect(s, cx + 5, cy - 16, 3, 3, GLOW)
    fill_rect(s, cx + 9, cy - 15, 2, 3, GLOW)
    put_px(s, cx + 6, cy - 15, rgba("#ffffff"))

    orb_x = cx + 18 + (5 if frame == 2 else 0)
    orb_y = cy - 3
    fill_ellipse(s, orb_x, orb_y, 5, 5, GLOW)
    fill_ellipse(s, orb_x, orb_y, 3, 3, rgba("#ffffff"))

    return add_outline(s, rgba("#1b1130"))


def build_enemies(out_dir: str) -> None:
    specs = {
        "gobelin": (_gobelin_frame, 64, 64),
        "slime": (_slime_frame, 64, 64),
        "loup": (_loup_frame, 72, 64),
        "corbeau": (_corbeau_frame, 72, 64),
        "golem": (_golem_frame, 72, 72),
        "spectre": (_spectre_frame, 64, 72),
    }
    for name, (fn, fw, fh) in specs.items():
        sheet = Image.new("RGBA", (fw * 4, fh), (0, 0, 0, 0))
        for f in range(4):
            sheet.alpha_composite(fn(f), (f * fw, 0))
        sheet.save(f"{out_dir}/enemy_{name}.png")


def build_vfx_sheet(out_path: str) -> None:
    fw = 64
    sheet = Image.new("RGBA", (fw * 8, fw), (0, 0, 0, 0))

    for f in range(3):
        im = Image.new("RGBA", (fw, fw), (0, 0, 0, 0))
        max_t = 0.45 if f == 0 else (0.95 if f == 1 else 1.0)
        min_t = 0.0 if f < 2 else 0.45
        for i in range(48):
            t = i / 47.0
            if t < min_t or t > max_t:
                continue
            ang = -1.1 + t * 2.2
            r = 22.0
            px = int(30 + math.cos(ang) * r)
            py = int(32 + math.sin(ang) * r)
            taper = math.sin(t * math.pi)
            thick = max(1, int(round(3.5 * taper)))
            fill_ellipse(im, px, py, thick + 1, thick + 1, rgba("#8ce0ff"))
            fill_ellipse(im, px, py, thick, thick, rgba("#ffffff"))
        if f == 1:
            for sx, sy in [(46, 16), (52, 32), (44, 48)]:
                draw_line_px(im, sx - 3, sy, sx + 3, sy, rgba("#ffffff"))
                draw_line_px(im, sx, sy - 3, sx, sy + 3, rgba("#b8ecff"))
        sheet.alpha_composite(im, (f * fw, 0))

    for f in range(2):
        im = Image.new("RGBA", (fw, fw), (0, 0, 0, 0))
        w_core = 4 if f == 0 else 2
        draw_line_px(im, 10, 54, 54, 10, rgba("#ffbd38"), w_core + 4)
        draw_line_px(im, 10, 54, 54, 10, rgba("#fff39c"), w_core + 2)
        draw_line_px(im, 10, 54, 54, 10, rgba("#ffffff"), w_core)
        if f == 0:
            draw_line_px(im, 32, 8, 32, 56, rgba("#fff5b8"), 2)
            draw_line_px(im, 14, 32, 50, 32, rgba("#ffe478"), 2)
        for sx, sy in [(18, 20), (46, 22), (22, 46), (44, 44)]:
            d = 4 - f
            draw_line_px(im, sx - d, sy, sx + d, sy, rgba("#ffffff"))
            draw_line_px(im, sx, sy - d, sx, sy + d, rgba("#ffe478"))
        sheet.alpha_composite(im, ((3 + f) * fw, 0))

    for f in range(2):
        im = Image.new("RGBA", (fw, fw), (0, 0, 0, 0))
        ry = 44 - f * 10
        for i in range(24):
            a = i * (math.tau / 24.0)
            px = int(32 + math.cos(a) * (18 + f * 3))
            py = int(ry + math.sin(a) * 6)
            put_px(im, px, py, rgba("#6bf29c"))
            put_px(im, px, py - 1, rgba("#c9ffdb"))
        spots = [(20, 44 - f * 12), (32, 32 - f * 14), (44, 42 - f * 10), (26, 22 - f * 8), (39, 20 - f * 10)]
        for sx, sy in spots:
            draw_line_px(im, sx - 3, sy, sx + 3, sy, rgba("#9effbc"))
            draw_line_px(im, sx, sy - 3, sx, sy + 3, rgba("#ffffff"))
        sheet.alpha_composite(im, ((5 + f) * fw, 0))

    im = Image.new("RGBA", (fw, fw), (0, 0, 0, 0))
    for offset in [-11, 0, 11]:
        for i in range(26):
            t = i / 25.0
            px = int(14 + offset + t * 30)
            py = int(16 + t * 32 + math.sin(t * math.pi) * 4)
            r = 2 if 0.25 < t < 0.75 else 1
            fill_ellipse(im, px, py, r, r, rgba("#ff4740"))
            if 0.3 < t < 0.7:
                put_px(im, px, py, rgba("#fff0cf"))
    sheet.alpha_composite(im, (7 * fw, 0))

    sheet.save(out_path)


def _draw_battle_bg(biome: str, out_path: str) -> None:
    w, h = 480, 270
    horizon = 148
    bg = Image.new("RGBA", (w, h), (0, 0, 0, 255))

    if biome == "forest":
        sky_top = rgba("#2f5a66")
        sky_bot = rgba("#98cca0")
        mtn_far = rgba("#355c63")
        mtn_near = rgba("#264743")
        floor_top = rgba("#549c4b")
        floor_bot = rgba("#2a592e")
        path_col = rgba("#96825b")
    elif biome == "shore":
        sky_top = rgba("#4277bd")
        sky_bot = rgba("#ffcf87")
        mtn_far = rgba("#5f83b5")
        mtn_near = rgba("#416187")
        floor_top = rgba("#70c45f")
        floor_bot = rgba("#397a41")
        path_col = rgba("#dfd099")
    else:
        sky_top = rgba("#4f9ed6")
        sky_bot = rgba("#ffe8b0")
        mtn_far = rgba("#7caac7")
        mtn_near = rgba("#548583")
        floor_top = rgba("#70c45d")
        floor_bot = rgba("#397d3d")
        path_col = rgba("#cfb276")

    for y in range(horizon):
        t = y / float(horizon - 1)
        for x in range(w):
            dith = 0.025 if ((x + y) % 2 == 0) else -0.025
            c = lerp_color(sky_top, sky_bot, max(0.0, min(1.0, t + dith)))
            put_px(bg, x, y, c)

    sun_x, sun_y = (375, 50) if biome != "forest" else (240, 44)
    fill_ellipse(bg, sun_x, sun_y, 26, 26, rgba("#fff4c4", 90))
    fill_ellipse(bg, sun_x, sun_y, 14, 14, rgba("#fffbe0", 210))

    if biome != "forest":
        for cx, cy in [(86, 40), (228, 30), (328, 60)]:
            for ox, oy, rx, ry in [(-18, 2, 16, 6), (0, -2, 22, 8), (18, 2, 15, 5)]:
                fill_ellipse(bg, cx + ox, cy + oy + 2, rx, ry, rgba("#d8e4ec", 170))
                fill_ellipse(bg, cx + ox, cy + oy, rx - 1, ry - 1, rgba("#fff9eb", 220))

    for x in range(w):
        h1 = int(34 + math.sin(x * 0.015) * 20 + math.sin(x * 0.041 + 1.2) * 10)
        for y in range(horizon - h1, horizon):
            put_px(bg, x, y, mtn_far)
        h2 = int(19 + math.sin(x * 0.024 + 2.1) * 12 + math.cos(x * 0.055) * 6)
        for y in range(horizon - h2, horizon):
            put_px(bg, x, y, mtn_near)

    for tx in range(0, w + 12, 11):
        n = hash2d(tx, 5, 17)
        if n % 3 == 0:
            th = 24 + (n % 16)
            for dy in range(th):
                hw = max(1, int(dy * 0.45))
                yy = horizon - th + dy
                for dx in range(-hw, hw + 1):
                    c = rgba("#1d452b") if dx > 0 else rgba("#2e6b3a")
                    put_px(bg, tx + dx, yy, c)
        else:
            th = 18 + (n % 14)
            tw = 8 + (n % 5)
            fill_ellipse(bg, tx, horizon - th // 2, tw, th // 2 + 2, rgba("#255732"))
            fill_ellipse(bg, tx - 2, horizon - th // 2 - 2, max(2, tw - 3), max(2, th // 3), rgba("#3b8744"))

    if biome != "shore":
        rx = 184 if biome == "meadow" else 284
        fill_rect(bg, rx, horizon - 46, 13, 46, rgba("#5a6066"))
        fill_rect(bg, rx + 2, horizon - 45, 5, 45, rgba("#838a91"))
        fill_rect(bg, rx + 31, horizon - 38, 12, 38, rgba("#5a6066"))
        fill_rect(bg, rx + 33, horizon - 37, 4, 37, rgba("#838a91"))
        fill_rect(bg, rx - 3, horizon - 51, 49, 8, rgba("#6b7278"))
        fill_rect(bg, rx - 2, horizon - 51, 47, 3, rgba("#9fa8b0"))
        for joint in [12, 24, 36]:
            draw_line_px(bg, rx + joint, horizon - 51, rx + joint, horizon - 44, rgba("#43484d"))
        for vx, vy in [(rx + 4, horizon - 47), (rx + 12, horizon - 44), (rx + 34, horizon - 36)]:
            fill_ellipse(bg, vx, vy, 5, 3, rgba("#39803f"))
            fill_ellipse(bg, vx - 1, vy - 1, 3, 2, rgba("#64ba59"))
    else:
        for y in range(horizon - 10, horizon + 18):
            for x in range(110, 380):
                wave = math.sin(x * 0.25 + y * 0.7)
                c = rgba("#3e91d4") if wave < 0.5 else rgba("#9ce5ff")
                put_px(bg, x, y, c)

    for y in range(horizon, h):
        t = (y - horizon) / float(h - horizon - 1)
        base = lerp_color(floor_top, floor_bot, t)
        for x in range(w):
            n = hash2d(x, y, 512)
            c = base
            if n % 17 == 0:
                c = lerp_color(base, rgba("#a7eb78"), 0.25)
            elif n % 13 == 0:
                c = lerp_color(base, rgba("#1e4522"), 0.22)
            put_px(bg, x, y, c)

    fill_ellipse(bg, w * 0.5, horizon + 36, 198, 22, lerp_color(path_col, floor_bot, 0.35))
    fill_ellipse(bg, w * 0.5, horizon + 35, 184, 17, path_col)
    for i in range(32):
        n = hash2d(i, 77, 19)
        px = 76 + (n % 328)
        py = horizon + 23 + ((n >> 4) % 25)
        put_px(bg, px, py, lerp_color(path_col, rgba("#5c4a2e"), 0.45))
        put_px(bg, px + 1, py, lerp_color(path_col, rgba("#fff3cf"), 0.35))

    for x in range(10, w - 10, 14):
        n = hash2d(x, 88, 33)
        gy = horizon + 4 + (n % 12)
        for dx in [-2, 0, 2]:
            draw_line_px(bg, x + dx, gy + 5, x + dx + (dx // 2), gy, rgba("#2c6b32"), 1)
        if n % 3 == 0:
            put_px(bg, x, gy - 1, rgba("#ffe46b") if n % 2 else rgba("#ffa8c2"))

    bg.save(out_path)


def build_battle_bgs(out_dir: str) -> None:
    for biome in ("meadow", "forest", "shore"):
        _draw_battle_bg(biome, f"{out_dir}/battle_bg_{biome}.png")
