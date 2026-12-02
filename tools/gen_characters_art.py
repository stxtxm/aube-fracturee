"""PNJ de la carte (Orso, Mira), portraits de dialogue et boss Nocturne."""

import math
import os

from PIL import Image

from art_common import rgba, lerp_color, put_px, fill_ellipse, fill_rect, draw_line_px, add_outline, hash2d

HERE = os.path.dirname(os.path.abspath(__file__))

FW, FH = 32, 44
OUTLINE = rgba("#211612")
EYE = rgba("#1f1614")
WHITE = rgba("#ffffff")

SKIN = rgba("#f5caa0")
SKIN_D = rgba("#dfaa7e")
CHEEK = rgba("#f2a488")

# Cycle copié du héros (gen_world_art._draw_hero_frame) : (bob, head_bob, step_l, step_r) par colonne.
# La colonne 7 des PNJ est un geste, pieds au sol.
FRONT_POSE = [
    (0, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 0),
    (1, 1, -2, 2), (-1, -1, -1, 0), (1, 1, 2, -2), (-1, -1, 0, -1),
    (0, 0, 0, 0),
]
# Profil : (stride_f, lift_f, lift_b)
SIDE_STRIDE = [(0, 0, 0)] * 3 + [(-4, -1, 0), (-2, -2, 0), (4, 0, -1), (2, 0, -2), (0, 0, 0)]


def fill_ellipse_rows(img, cx, cy, rx, ry, col, y_min=-9999, y_max=9999):
    """fill_ellipse limité à une bande de lignes (bonnets, foulards, coupes nettes)."""
    for y in range(max(0, int(cy - ry - 1), y_min), min(img.height - 1, int(cy + ry + 1), y_max) + 1):
        dy = (y + 0.5 - cy) / ry
        for x in range(max(0, int(cx - rx - 1)), min(img.width - 1, int(cx + rx + 1)) + 1):
            dx = (x + 0.5 - cx) / rx
            if dx * dx + dy * dy <= 1.0:
                put_px(img, x, y, col)


def _glow_on_empty(img, gx, gy, radius, col, max_alpha):
    """Halo doux posé seulement sur les pixels vides (n'abîme ni contour ni corps)."""
    for y in range(int(gy - radius - 1), int(gy + radius + 2)):
        for x in range(int(gx - radius - 1), int(gx + radius + 2)):
            if not (0 <= x < img.width and 0 <= y < img.height) or img.getpixel((x, y))[3] > 0:
                continue
            d = math.hypot(x + 0.5 - gx, y + 0.5 - gy)
            if d <= radius:
                a = int(max_alpha * (1.0 - d / radius) ** 0.8)
                if a > 8:
                    img.putpixel((x, y), (col[0], col[1], col[2], a))


# ---------------------------------------------------------------- Orso

O_SKIN = rgba("#edbf97")
O_SKIN_D = rgba("#d09c74")
O_NOSE = rgba("#e2866c")
BEARD = rgba("#f4f1ea")
BEARD_D = rgba("#c9c4c2")
BEARD_DD = rgba("#9d97a0")
CAP = rgba("#3e3c4a")
CAP_D = rgba("#2a2834")
CAP_L = rgba("#5a5769")
COAT = rgba("#2f4573")
COAT_D = rgba("#1f2d4e")
COAT_L = rgba("#4a649c")
BRASS = rgba("#e8bb4a")
BRASS_D = rgba("#a5772a")
O_PANTS = rgba("#3a3942")
O_BOOT = rgba("#6b4329")
O_BOOT_L = rgba("#8f5f3a")
LAMP = rgba("#ffd761")
LAMP_CORE = rgba("#fffbe0")
LAMP_GLOW = rgba("#ffcf4a")


def _lantern(img, x, y):
    """Lanterne de laiton 4x7 ; (x, y) = coin haut-gauche de l'anse."""
    put_px(img, x + 1, y, BRASS)
    put_px(img, x + 2, y, BRASS)
    put_px(img, x, y + 1, BRASS_D)
    put_px(img, x + 3, y + 1, BRASS_D)
    fill_rect(img, x, y + 2, 4, 1, BRASS)
    fill_rect(img, x, y + 3, 4, 3, BRASS_D)
    fill_rect(img, x + 1, y + 3, 2, 3, LAMP)
    put_px(img, x + 1, y + 4, LAMP_CORE)
    fill_rect(img, x, y + 6, 4, 1, BRASS)


def _orso_front(s, frame, back):
    bob, head_bob, step_l, step_r = FRONT_POSE[frame]
    cx, hy = 16, 11 + head_bob
    gesture = frame == 7

    fill_rect(s, cx - 5, 32, 4, 5, O_PANTS)
    fill_rect(s, cx + 1, 32, 4, 5, O_PANTS)
    for bx, by in ((cx - 6, 36 + step_l // 2), (cx + 1, 36 + step_r // 2)):
        fill_rect(s, bx, by, 5, 5, O_BOOT)
        if not back:
            fill_rect(s, bx + 1, by + 1, 3, 2, O_BOOT_L)

    # Bras : à l'écran, gauche = bras droit d'Orso de face (l'inverse de dos).
    arm_l = step_r // 2
    arm_r = step_l // 2
    lamp_side = -1 if back else 1
    for side, swing in ((-1, arm_l), (1, arm_r)):
        ax = cx - 9 if side < 0 else cx + 6
        if gesture and side != lamp_side:
            draw_line_px(s, ax + 1, 21 + bob, ax + 1 + side * 2, 14 + bob, COAT_D, 3)
            fill_rect(s, ax + side * 2, 10 + bob, 3, 3, O_SKIN)
            put_px(s, ax + 1 + side * 2, 8 + bob, O_SKIN)
            put_px(s, ax + 1 + side * 2, 9 + bob, O_SKIN)
            continue
        fill_rect(s, ax, 20 + bob + swing, 3, 8, COAT_D)
        fill_rect(s, ax, 26 + bob + swing, 3, 1, COAT_L)
        fill_rect(s, ax, 27 + bob + swing, 3, 2, O_SKIN_D if back else O_SKIN)
        if side == lamp_side:
            _lantern(s, ax + (0 if side > 0 else -1), 29 + bob + swing)

    top = 19 + bob
    fill_rect(s, cx - 6, top, 12, 14, COAT)
    fill_rect(s, cx - 7, top + 9, 14, 5, COAT)
    fill_rect(s, cx - 6, top, 2, 13, COAT_L)
    fill_rect(s, cx + 4, top + 1, 2, 13, COAT_D)
    fill_rect(s, cx + 5, top + 9, 2, 5, COAT_D)
    if back:
        fill_rect(s, cx - 6, top - 1, 12, 2, COAT_L)
        fill_rect(s, cx - 4, top + 8, 8, 1, COAT_D)
        put_px(s, cx - 4, top + 8, BRASS)
        put_px(s, cx + 3, top + 8, BRASS)
        fill_rect(s, cx, top + 9, 1, 5, COAT_D)
    else:
        fill_rect(s, cx - 1, top + 4, 1, 10, COAT_D)
        for yy in (top + 5, top + 8, top + 11):
            put_px(s, cx - 3, yy, BRASS)
            put_px(s, cx + 2, yy, BRASS)

    if back:
        # De dos : nuque, couronne de cheveux blancs sous le bonnet, barbe qui déborde des joues.
        fill_ellipse(s, cx, hy, 7, 7, BEARD)
        fill_ellipse_rows(s, cx + 3, hy + 1, 4, 5, BEARD_D, y_min=hy)
        fill_rect(s, cx - 2, hy + 1, 1, 3, BEARD_D)
        fill_rect(s, cx - 5, hy, 1, 2, BEARD_D)
        fill_rect(s, cx - 2, hy + 5, 4, 2, O_SKIN_D)
        fill_rect(s, cx - 8, hy + 1, 2, 5, BEARD)
        fill_rect(s, cx + 6, hy + 1, 2, 5, BEARD)
        put_px(s, cx - 8, hy + 5, BEARD_D)
        put_px(s, cx + 7, hy + 5, BEARD_D)
        put_px(s, cx + 7, hy + 4, BEARD_D)
    else:
        fill_ellipse(s, cx, hy, 7, 7, O_SKIN)
        fill_rect(s, cx - 7, hy - 2, 2, 6, BEARD)
        fill_rect(s, cx + 5, hy - 2, 2, 6, BEARD)
        brow = hy - 3 if gesture else hy - 2
        fill_rect(s, cx - 6, brow, 4, 1, BEARD)
        fill_rect(s, cx + 2, brow, 4, 1, BEARD)
        put_px(s, cx - 6, brow + 1, BEARD_D)
        put_px(s, cx + 5, brow + 1, BEARD_D)
        if frame == 2:
            fill_rect(s, cx - 4, hy + 1, 2, 1, EYE)
            fill_rect(s, cx + 2, hy + 1, 2, 1, EYE)
        else:
            fill_rect(s, cx - 4, hy, 2, 2, EYE)
            fill_rect(s, cx + 2, hy, 2, 2, EYE)
        put_px(s, cx - 5, hy + 2, O_NOSE)
        put_px(s, cx + 4, hy + 2, O_NOSE)
        fill_rect(s, cx - 1, hy + 1, 2, 2, O_NOSE)
        fill_ellipse(s, cx, hy + 7, 6.5, 4.5, BEARD)
        fill_rect(s, cx - 4, hy + 3, 8, 2, BEARD)
        put_px(s, cx - 4, hy + 4, BEARD_D)
        put_px(s, cx + 3, hy + 4, BEARD_D)
        fill_rect(s, cx + 2, hy + 7, 3, 3, BEARD_D)
        put_px(s, cx - 2, hy + 9, BEARD_D)
        put_px(s, cx, hy + 10, BEARD_DD)
        if gesture:
            fill_rect(s, cx - 1, hy + 5, 2, 1, rgba("#6e2a2a"))

    # Bonnet de laine (dôme + revers côtelé)
    fill_ellipse_rows(s, cx, hy - 4, 8, 6, CAP, y_max=hy - 5)
    fill_ellipse_rows(s, cx - 2, hy - 7, 4, 3, CAP_L, y_max=hy - 6)
    fill_rect(s, cx - 8, hy - 5, 16, 3, CAP_L)
    for rx in range(cx - 7, cx + 8, 2):
        put_px(s, rx, hy - 4, CAP)
        put_px(s, rx, hy - 3, CAP_D)


def _orso_side(s, frame):
    bob, head_bob, _, _ = FRONT_POSE[frame]
    stride_f, lift_f, lift_b = SIDE_STRIDE[frame]
    stride_b = -stride_f
    cx, hy = 16, 11 + head_bob
    gesture = frame == 7

    draw_line_px(s, cx, 32, cx + stride_b, 37, O_PANTS, 3)
    fill_rect(s, cx - 3 + stride_b, 36 + lift_b, 5, 5, O_BOOT)
    draw_line_px(s, cx, 32, cx + stride_f, 37, O_PANTS, 3)
    fill_rect(s, cx - 3 + stride_f, 36 + lift_f, 5, 5, O_BOOT_L)
    fill_rect(s, cx - 3 + stride_f, 38 + lift_f, 5, 3, O_BOOT)

    if gesture:
        # Bras lointain levé vers l'avant (explique / montre le large)
        draw_line_px(s, cx - 2, 22 + bob, cx - 9, 15 + bob, COAT_D, 3)
        fill_rect(s, cx - 12, 12 + bob, 3, 3, O_SKIN)
        put_px(s, cx - 13, 11 + bob, O_SKIN)

    top = 19 + bob
    fill_rect(s, cx - 5, top, 10, 14, COAT)
    fill_rect(s, cx - 6, top + 9, 12, 5, COAT)
    fill_rect(s, cx - 5, top, 3, 13, COAT_L)
    fill_rect(s, cx + 3, top + 1, 2, 13, COAT_D)
    fill_rect(s, cx - 6, top - 1, 6, 2, COAT_L)
    for yy in (top + 5, top + 8, top + 11):
        put_px(s, cx - 4, yy, BRASS)

    swing = stride_b // 2
    fill_rect(s, cx - 1 + swing, 20 + bob, 4, 8, COAT_D)
    fill_rect(s, cx - 1 + swing, 26 + bob, 4, 1, COAT_L)
    fill_rect(s, cx - 1 + swing, 27 + bob, 4, 2, O_SKIN)
    _lantern(s, cx - 1 + swing, 29 + bob)

    fill_ellipse(s, cx, hy, 7, 7, O_SKIN)
    fill_ellipse(s, cx + 3, hy, 4, 4, BEARD)
    fill_rect(s, cx + 2, hy - 3, 5, 3, BEARD)
    for lx in (cx + 4, cx + 6):
        fill_rect(s, lx, hy, 1, 3, BEARD_D)
    fill_rect(s, cx + 1, hy, 2, 3, O_SKIN_D)
    brow = hy - 3 if gesture else hy - 2
    fill_rect(s, cx - 7, brow, 5, 1, BEARD)
    fill_rect(s, cx - 6, brow + 1, 3, 1, BEARD_D)
    if frame == 2:
        fill_rect(s, cx - 6, hy + 1, 2, 1, EYE)
    else:
        fill_rect(s, cx - 6, hy, 2, 2, EYE)
    fill_rect(s, cx - 8, hy + 1, 2, 2, O_SKIN)
    put_px(s, cx - 8, hy + 2, O_NOSE)
    put_px(s, cx - 3, hy + 2, O_NOSE)
    fill_rect(s, cx - 7, hy + 3, 6, 2, BEARD)
    fill_ellipse(s, cx - 2, hy + 7, 5.5, 4.5, BEARD)
    fill_rect(s, cx + 1, hy + 2, 2, 5, BEARD)
    fill_rect(s, cx, hy + 7, 3, 3, BEARD_D)
    put_px(s, cx - 5, hy + 10, BEARD_D)
    if gesture:
        put_px(s, cx - 6, hy + 5, rgba("#6e2a2a"))

    fill_ellipse_rows(s, cx + 1, hy - 4, 8, 6, CAP, y_max=hy - 5)
    fill_ellipse_rows(s, cx - 1, hy - 7, 4, 3, CAP_L, y_max=hy - 6)
    fill_rect(s, cx - 7, hy - 5, 16, 3, CAP_L)
    for rx in range(cx - 6, cx + 9, 2):
        put_px(s, rx, hy - 4, CAP)
        put_px(s, rx, hy - 3, CAP_D)


def _orso_frame(direction: int, frame: int) -> Image.Image:
    s = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    if direction in (0, 1):
        _orso_front(s, frame, back=direction == 1)
    else:
        _orso_side(s, frame)
    out = add_outline(s, OUTLINE)
    # Halo de la lanterne : on retrouve son verre (LAMP_CORE) pour centrer la lueur.
    for y in range(FH):
        for x in range(FW):
            if out.getpixel((x, y)) == LAMP_CORE:
                _glow_on_empty(out, x + 1.0, y + 0.5, 5.0, LAMP_GLOW, 110)
    if direction == 3:
        out = out.transpose(Image.FLIP_LEFT_RIGHT)
    return out


# ---------------------------------------------------------------- Mira

HAIR_M = rgba("#ad4a2b")
HAIR_ML = rgba("#da7440")
HAIR_MD = rgba("#76301e")
SCARF_G = rgba("#3f9e57")
SCARF_GL = rgba("#73c97a")
SCARF_GD = rgba("#286b3b")
BLOUSE = rgba("#f7eedb")
BLOUSE_D = rgba("#d9c8a8")
VEST = rgba("#2a8a86")
VEST_L = rgba("#4bb4aa")
VEST_D = rgba("#1b5f5f")
SKIRT = rgba("#7c4a2b")
SKIRT_D = rgba("#58321c")
SKIRT_L = rgba("#9e6542")
APRON = rgba("#f4ecdc")
APRON_D = rgba("#d3c4a6")
M_BOOT = rgba("#4d3121")
M_BOOT_L = rgba("#6f4a32")
LIP = rgba("#cf5f5a")


def _skirt(s, cx, top, hem, shift, back):
    """Jupe évasée : 12 px à la taille, 16 px à l'ourlet ; shift = balancement de la marche."""
    for y in range(top, hem + 1):
        t = (y - top) / max(1, hem - top)
        half = 6 + t * 2.2
        off = int(round(shift * t))
        x0 = int(round(cx - half)) + off
        x1 = int(round(cx + half)) - 1 + off
        for x in range(x0, x1 + 1):
            c = SKIRT
            if x <= x0 + 1:
                c = SKIRT_L
            elif x >= x1 - 1:
                c = SKIRT_D
            elif y > top + 3 and (x - off - cx) in (-4, 3):
                c = SKIRT_D
            put_px(s, x, y, c)
    if not back:
        fill_rect(s, cx - 3, top, 6, hem - top, APRON)
        fill_rect(s, cx + 2, top + 1, 1, hem - top - 1, APRON_D)
        fill_rect(s, cx - 3, hem - 1, 6, 1, APRON_D)


def _mira_hair_top(s, cx, hy):
    fill_ellipse(s, cx, hy - 4, 8, 4, HAIR_M)
    fill_rect(s, cx - 7, hy - 5, 3, 8, HAIR_M)
    fill_rect(s, cx + 4, hy - 5, 3, 8, HAIR_M)
    put_px(s, cx - 7, hy + 3, HAIR_MD)
    put_px(s, cx + 6, hy + 3, HAIR_MD)


def _mira_front(s, frame, back):
    bob, head_bob, step_l, step_r = FRONT_POSE[frame]
    cx, hy = 16, 11 + head_bob
    wave = frame == 7

    fill_rect(s, cx - 5, 37 + step_l // 2, 4, 4, M_BOOT)
    fill_rect(s, cx + 1, 37 + step_r // 2, 4, 4, M_BOOT)
    if not back:
        put_px(s, cx - 4, 38 + step_l // 2, M_BOOT_L)
        put_px(s, cx + 2, 38 + step_r // 2, M_BOOT_L)

    arm_l = step_r // 2
    arm_r = step_l // 2
    for side, swing in ((-1, arm_l), (1, arm_r)):
        ax = cx - 9 if side < 0 else cx + 6
        waving = wave and side == (1 if back else -1)
        if waving:
            fill_rect(s, ax, 19 + bob, 3, 3, BLOUSE)
            draw_line_px(s, ax + 1 + side, 18 + bob, ax + 1 + side * 2, 12 + bob, SKIN, 2)
            fill_rect(s, ax + side * 2, 8 + bob, 3, 3, SKIN)
            put_px(s, ax + side * 2, 7 + bob, SKIN)
            put_px(s, ax + 2 + side * 2, 7 + bob, SKIN)
            put_px(s, ax + (3 if side > 0 else -1) + side * 2, 9 + bob, SKIN)
            continue
        # Manches retroussées : épaule bouffante crème, avant-bras nus.
        fill_rect(s, ax, 20 + bob + swing, 3, 4, BLOUSE)
        fill_rect(s, ax + (0 if side < 0 else 2), 21 + bob + swing, 1, 3, BLOUSE_D)
        fill_rect(s, ax, 24 + bob + swing, 3, 5, SKIN_D if back else SKIN)
        fill_rect(s, ax + (0 if side < 0 else 2), 24 + bob + swing, 1, 5, SKIN_D)

    _skirt(s, cx, 29 + bob, 37, (step_l - step_r) // 3, back)

    top = 20 + bob
    fill_rect(s, cx - 6, top, 12, 10, VEST)
    fill_rect(s, cx - 6, top, 1, 10, VEST_L)
    fill_rect(s, cx + 5, top, 1, 10, VEST_D)
    if back:
        fill_rect(s, cx - 1, top + 2, 1, 7, VEST_D)
        fill_rect(s, cx - 6, top + 9, 12, 1, APRON_D)
        fill_rect(s, cx - 2, top + 8, 4, 3, APRON)
        put_px(s, cx - 3, top + 11, APRON)
        put_px(s, cx + 2, top + 11, APRON)
        fill_rect(s, cx - 3, top - 1, 6, 1, BLOUSE)
    else:
        fill_rect(s, cx - 2, top, 4, 3, BLOUSE)
        fill_rect(s, cx - 1, top + 3, 2, 2, BLOUSE)
        put_px(s, cx - 1, top + 6, VEST_D)
        put_px(s, cx - 1, top + 8, VEST_D)
        put_px(s, cx - 3, top + 2, VEST_L)
        fill_rect(s, cx - 6, top + 9, 12, 1, APRON)
        fill_rect(s, cx - 3, top - 1, 6, 1, BLOUSE)
        put_px(s, cx - 3, top, BLOUSE)
        put_px(s, cx + 2, top, BLOUSE)

    if back:
        fill_ellipse(s, cx, hy, 7, 7, HAIR_M)
        fill_rect(s, cx - 4, hy - 6, 6, 2, HAIR_ML)
        fill_rect(s, cx - 5, hy + 4, 10, 2, HAIR_MD)
        for lx in (cx - 4, cx + 3):
            fill_rect(s, lx, hy + 1, 1, 3, HAIR_MD)
    else:
        fill_ellipse(s, cx, hy, 7, 7, SKIN)
        fill_rect(s, cx - 3, hy + 6, 6, 1, SKIN_D)
        put_px(s, cx - 5, hy + 3, CHEEK)
        put_px(s, cx + 4, hy + 3, CHEEK)
        if wave:
            for ex in (cx - 5, cx + 1):
                put_px(s, ex, hy + 1, EYE)
                put_px(s, ex + 1, hy, EYE)
                put_px(s, ex + 2, hy, EYE)
                put_px(s, ex + 3, hy + 1, EYE)
            fill_rect(s, cx - 1, hy + 4, 2, 2, rgba("#8c2f2f"))
            put_px(s, cx - 1, hy + 5, LIP)
        else:
            if frame == 2:
                fill_rect(s, cx - 4, hy + 1, 2, 1, EYE)
                fill_rect(s, cx + 2, hy + 1, 2, 1, EYE)
            else:
                fill_rect(s, cx - 4, hy, 2, 3, EYE)
                fill_rect(s, cx + 2, hy, 2, 3, EYE)
                put_px(s, cx - 4, hy, WHITE)
                put_px(s, cx + 2, hy, WHITE)
            put_px(s, cx - 5, hy, EYE)
            put_px(s, cx + 4, hy, EYE)
            fill_rect(s, cx - 1, hy + 5, 2, 1, LIP)
        _mira_hair_top(s, cx, hy)
        fill_rect(s, cx - 3, hy - 3, 3, 1, HAIR_M)
        fill_rect(s, cx + 1, hy - 3, 2, 1, HAIR_M)
        put_px(s, cx - 3, hy - 2, HAIR_M)
        put_px(s, cx - 2, hy - 6, HAIR_ML)
        put_px(s, cx - 1, hy - 6, HAIR_ML)

    if back:
        # De dos : chignon cerné, bandeau vert noué sous le chignon, deux pans.
        fill_ellipse(s, cx, hy - 5, 3.5, 3.5, HAIR_MD)
        fill_ellipse(s, cx, hy - 5.5, 2.5, 2.5, HAIR_M)
        put_px(s, cx - 1, hy - 7, HAIR_ML)
        put_px(s, cx - 2, hy - 6, HAIR_ML)
        for x in range(cx - 7, cx + 7):
            u = (x + 0.5 - cx) / 7.0
            y = hy - 1 + int(round((1.0 - u * u) * 1.4))
            put_px(s, x, y, SCARF_G)
            put_px(s, x, y + 1, SCARF_GD)
        fill_rect(s, cx - 1, hy, 2, 2, SCARF_GL)
        draw_line_px(s, cx - 1, hy + 2, cx - 3, hy + 5, SCARF_G)
        draw_line_px(s, cx, hy + 2, cx + 2, hy + 6, SCARF_GD)
        return
    # Foulard vert en bandeau + chignon qui dépasse derrière le crâne
    fill_ellipse(s, cx + 1, hy - 8, 2.5, 2.5, HAIR_M)
    put_px(s, cx, hy - 10, HAIR_ML)
    put_px(s, cx + 2, hy - 7, HAIR_MD)
    for x in range(cx - 8, cx + 8):
        u = (x + 0.5 - cx) / 8.0
        y = hy - 6 + int(round(u * u * 3))
        put_px(s, x, y, SCARF_GL if x < cx else SCARF_G)
        put_px(s, x, y + 1, SCARF_G if x < cx + 3 else SCARF_GD)


def _mira_side(s, frame):
    bob, head_bob, _, _ = FRONT_POSE[frame]
    stride_f, lift_f, lift_b = SIDE_STRIDE[frame]
    cx, hy = 16, 11 + head_bob
    wave = frame == 7

    fill_rect(s, cx - 3 - stride_f, 37 + lift_b, 5, 4, M_BOOT)
    fill_rect(s, cx - 3 + stride_f, 37 + lift_f, 5, 4, M_BOOT_L)
    fill_rect(s, cx - 3 + stride_f, 39 + lift_f, 5, 2, M_BOOT)

    top = 29 + bob
    for y in range(top, 38):
        t = (y - top) / 8.0
        off = int(round(-stride_f * 0.25 * t))
        x0 = cx - 5 - int(round(t * 2)) + off
        x1 = cx + 4 + int(round(t * 2)) + off
        for x in range(x0, x1 + 1):
            c = SKIRT_L if x <= x0 + 1 else (SKIRT_D if x >= x1 - 1 else SKIRT)
            put_px(s, x, y, c)
        put_px(s, x0, y, APRON)
        put_px(s, x0 + 1, y, APRON_D if y == 37 else APRON)

    tt = 20 + bob
    fill_rect(s, cx - 5, tt, 10, 10, VEST)
    fill_rect(s, cx - 5, tt, 2, 10, BLOUSE)
    put_px(s, cx - 3, tt, BLOUSE)
    fill_rect(s, cx + 3, tt + 1, 2, 9, VEST_D)
    fill_rect(s, cx - 2, tt + 1, 1, 9, VEST_L)
    fill_rect(s, cx - 6, tt + 9, 12, 1, APRON)
    fill_rect(s, cx + 4, tt + 9, 2, 3, APRON)

    if not wave:
        swing = stride_f // 2
        fill_rect(s, cx - 1 + swing, 20 + bob, 3, 4, BLOUSE)
        fill_rect(s, cx + 1 + swing, 21 + bob, 1, 3, BLOUSE_D)
        fill_rect(s, cx - 1 + swing, 24 + bob, 3, 5, SKIN)
        fill_rect(s, cx + 1 + swing, 24 + bob, 1, 5, SKIN_D)

    fill_ellipse(s, cx, hy, 7, 7, SKIN)
    fill_rect(s, cx - 4, hy + 6, 5, 1, SKIN_D)
    put_px(s, cx - 4, hy + 3, CHEEK)
    if wave:
        put_px(s, cx - 6, hy + 1, EYE)
        put_px(s, cx - 5, hy, EYE)
        put_px(s, cx - 4, hy + 1, EYE)
        fill_rect(s, cx - 6, hy + 4, 2, 2, rgba("#8c2f2f"))
    else:
        if frame == 2:
            fill_rect(s, cx - 5, hy + 1, 2, 1, EYE)
        else:
            fill_rect(s, cx - 5, hy, 2, 3, EYE)
            put_px(s, cx - 5, hy, WHITE)
        put_px(s, cx - 6, hy - 1, EYE)
        put_px(s, cx - 6, hy + 5, LIP)
    fill_ellipse(s, cx + 2, hy - 3, 6, 5, HAIR_M)
    fill_rect(s, cx - 6, hy - 6, 11, 4, HAIR_M)
    fill_rect(s, cx + 3, hy - 2, 4, 6, HAIR_M)
    fill_rect(s, cx - 4, hy - 7, 6, 2, HAIR_ML)
    put_px(s, cx - 7, hy - 3, HAIR_M)
    put_px(s, cx + 5, hy + 3, HAIR_MD)
    fill_ellipse(s, cx + 7, hy - 6, 3, 3, HAIR_M)
    put_px(s, cx + 6, hy - 7, HAIR_ML)
    for x in range(cx - 7, cx + 6):
        u = (x + 0.5 - cx) / 8.0
        y = hy - 6 + int(round(u * u * 2))
        put_px(s, x, y, SCARF_GL if x < cx - 2 else SCARF_G)
        put_px(s, x, y + 1, SCARF_G)
    fill_rect(s, cx + 5, hy - 5, 2, 2, SCARF_GD)
    tail = 1 if stride_f else 0
    put_px(s, cx + 7, hy - 3 + tail, SCARF_G)
    put_px(s, cx + 8, hy - 2 + tail, SCARF_GD)

    if wave:
        # Bras proche levé en avant : la main salue au-dessus du visage, sans le cacher.
        fill_rect(s, cx - 2, 20 + bob, 3, 3, BLOUSE)
        draw_line_px(s, cx - 2, 21 + bob, cx - 8, 13 + bob, SKIN, 2)
        fill_rect(s, cx - 11, 9 + bob, 3, 3, SKIN)
        put_px(s, cx - 11, 8 + bob, SKIN)
        put_px(s, cx - 9, 8 + bob, SKIN)
        put_px(s, cx - 12, 10 + bob, SKIN)


def _mira_frame(direction: int, frame: int) -> Image.Image:
    s = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    if direction in (0, 1):
        _mira_front(s, frame, back=direction == 1)
    else:
        _mira_side(s, frame)
    out = add_outline(s, OUTLINE)
    if direction == 3:
        out = out.transpose(Image.FLIP_LEFT_RIGHT)
    return out


def _build_sheet(frame_fn, out_path: str) -> None:
    sheet = Image.new("RGBA", (FW * 8, FH * 4), (0, 0, 0, 0))
    for d in range(4):
        for f in range(8):
            sheet.alpha_composite(frame_fn(d, f), (f * FW, d * FH))
    sheet.save(out_path)


def build_npcs(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    _build_sheet(_orso_frame, os.path.join(out_dir, "npc_orso.png"))
    _build_sheet(_mira_frame, os.path.join(out_dir, "npc_mira.png"))


# ---------------------------------------------------------------- Portraits 64x64 (3/4 face, tournés vers la droite)

PW = 64
NEUTRAL, HAPPY, WORRIED = 0, 1, 2

# Yeux en grilles : k cil, w blanc, i iris, j iris sombre, h reflet. Proche = œil gauche (plus large).
EYE_GRIDS = {
    (NEUTRAL, True): [".kkkkk", "kkwjjk", ".wwjhi", ".wwiii", "..wii."],
    (NEUTRAL, False): ["kkkk", "wjjk", "wjhi", "wiii", ".ii."],
    (HAPPY, True): ["......", "..kkk.", ".k...k", "k.....", "......"],
    (HAPPY, False): ["....", ".kk.", "k..k", "....", "...."],
    (WORRIED, True): [".kkkk.", "kwwwwk", ".wwjhw", ".wwiiw", ".wwiiw", "..ww.."],
    (WORRIED, False): [".kkk", "wwwk", "wjhw", "wiiw", "wiiw", ".ww."],
}


def _grid(img, x, y, rows, pal):
    for dy, row in enumerate(rows):
        for dx, ch in enumerate(row):
            if ch in pal:
                put_px(img, x + dx, y + dy, pal[ch])


def _poly(img, pts, col):
    from PIL import ImageDraw
    ImageDraw.Draw(img).polygon(pts, fill=col)


def _face_base(s, skin, skin_d):
    """Crâne + joue/menton en 3/4 ; oreille à gauche."""
    fill_ellipse(s, 30, 26, 14.5, 14.5, skin)
    _poly(s, [(17, 28), (20, 37), (27, 44), (33, 46), (38, 44), (42, 39), (45, 31), (44, 20)], skin)
    # ombre du cou + dessous de la mâchoire, côté oreille
    _poly(s, [(17, 30), (20, 38), (25, 42), (21, 42), (17, 36)], skin_d)
    fill_ellipse(s, 19, 32, 3.2, 4.2, skin)
    fill_rect(s, 18, 30, 2, 4, skin_d)


def _face_shade(s, skin_d):
    """Ombre douce sur la joue lointaine (lumière en haut à gauche)."""
    _poly(s, [(44, 24), (45, 31), (42, 39), (38, 44), (35, 45), (40, 40), (43, 32)], skin_d)


def _eyes(s, expr, iris, iris_d, ey=28):
    pal = {"k": EYE, "w": rgba("#fbf7f0"), "i": iris, "j": iris_d, "h": WHITE}
    _grid(s, 24, ey, EYE_GRIDS[(expr, True)], pal)
    _grid(s, 36, ey, EYE_GRIDS[(expr, False)], pal)


def _brows(s, expr, col, ey=28, thick=1):
    if expr == WORRIED:
        draw_line_px(s, 23, ey - 4, 28, ey - 6, col)
        draw_line_px(s, 36, ey - 6, 39, ey - 5, col)
    elif expr == HAPPY:
        draw_line_px(s, 23, ey - 4, 28, ey - 5, col)
        draw_line_px(s, 36, ey - 5, 39, ey - 4, col)
    else:
        draw_line_px(s, 23, ey - 3, 28, ey - 4, col)
        draw_line_px(s, 36, ey - 4, 39, ey - 3, col)
    if thick > 1:
        for x0, x1 in ((23, 28), (36, 39)):
            for x in range(x0, x1 + 1):
                for y in range(ey - 8, ey - 1):
                    if s.getpixel((x, y)) == col and s.getpixel((x, y - 1)) != col:
                        put_px(s, x, y - 1, col)
                        break


def _mouth(s, expr, lip, x=35, y=39):
    dark = rgba("#6b2626")
    if expr == HAPPY:
        fill_rect(s, x - 1, y - 1, 5, 2, dark)
        fill_rect(s, x, y + 1, 3, 1, dark)
        fill_rect(s, x - 1, y - 1, 5, 1, WHITE)
        put_px(s, x + 1, y + 1, rgba("#e0767a"))
    elif expr == WORRIED:
        fill_rect(s, x + 1, y - 1, 2, 3, dark)
        put_px(s, x + 1, y + 1, lip)
    else:
        fill_rect(s, x, y, 3, 1, lip)
        put_px(s, x + 3, y - 1, lip)


def _sweat(img, x, y):
    for dy, row in enumerate([".b.", ".b.", "bbb", "bwb", ".b."]):
        for dx, ch in enumerate(row):
            if ch != ".":
                put_px(img, x + dx, y + dy, rgba("#8fd3ff") if ch == "b" else WHITE)
    for dy, dx in ((0, 0), (0, 2), (1, 0), (1, 2), (2, -1), (2, 3), (3, -1), (3, 3), (4, 0), (4, 2), (5, 1), (-1, 1)):
        if img.getpixel((x + dx, y + dy))[3] == 0:
            put_px(img, x + dx, y + dy, rgba("#2a4a6a"))


def _blush(s, col, y=35):
    for x in (23, 24, 25, 40, 41):
        put_px(s, x, y, col)


def _bust(s, base, light, dark):
    for y in range(47, 64):
        # trapèze qui s'élargit vite puis tombe presque droit : épaules plutôt que cône
        hw = 13 + (y - 47) * 2.2 if y <= 51 else 21.8 + (y - 51) * 0.45
        x0 = int(round(29 - hw))
        x1 = int(round(29 + hw))
        for x in range(x0, x1 + 1):
            c = base
            if x <= x0 + 2:
                c = light
            elif x >= x1 - 3:
                c = dark
            put_px(s, x, y, c)


def _portrait_kael(expr):
    s = Image.new("RGBA", (PW, PW), (0, 0, 0, 0))
    HAIR, HAIR_L, HAIR_D = rgba("#633722"), rgba("#935736"), rgba("#43241a")
    SCARF, SCARF_D, SCARF_L = rgba("#de4b43"), rgba("#9c2b27"), rgba("#f57c6e")
    TUNIC, TUNIC_D, TUNIC_L = rgba("#3c72bd"), rgba("#264d88"), rgba("#6199de")
    LEATHER = rgba("#6b4428")

    _bust(s, TUNIC, TUNIC_L, TUNIC_D)
    draw_line_px(s, 13, 57, 19, 63, TUNIC_D, 2)
    draw_line_px(s, 42, 49, 26, 63, LEATHER, 3)
    draw_line_px(s, 41, 48, 26, 61, rgba("#8c5c38"))
    fill_rect(s, 24, 40, 10, 9, SKIN_D)
    _face_base(s, SKIN, SKIN_D)
    _face_shade(s, SKIN_D)
    _eyes(s, expr, rgba("#8a5a34"), rgba("#4a2a1a"))
    fill_rect(s, 42, 33, 1, 2, SKIN_D)
    put_px(s, 41, 35, SKIN_D)
    _mouth(s, expr, rgba("#b5624f"))
    if expr == HAPPY:
        _blush(s, CHEEK)

    # chevelure : masse arrière, pointes franches derrière, mèches avant qui encadrent les yeux
    fill_ellipse(s, 18, 21, 7.5, 11, HAIR)
    fill_ellipse_rows(s, 30, 24, 16, 15, HAIR, y_max=19)
    for pts in ([(16, 13), (7, 11), (15, 20)], [(14, 20), (5, 24), (14, 28)], [(14, 27), (9, 35), (18, 32)],
                [(20, 10), (15, 3), (27, 9)], [(28, 9), (30, 2), (35, 9)], [(36, 10), (42, 5), (42, 14)]):
        _poly(s, pts, HAIR)
    for pts in ([(17, 17), (20, 30), (24, 19)], [(22, 17), (27, 24), (30, 18)], [(29, 17), (33, 25), (36, 17)],
                [(35, 16), (40, 24), (42, 17)], [(41, 15), (45, 29), (46, 18)]):
        _poly(s, pts, HAIR)
    for pts in ([(19, 11), (26, 17), (23, 9)], [(30, 10), (35, 15), (33, 8)], [(10, 12), (17, 15), (16, 13)]):
        _poly(s, pts, HAIR_L)
    fill_ellipse(s, 27, 13, 6, 2.5, HAIR_L)
    for pts in ([(25, 18), (27, 23), (28, 18)], [(37, 18), (40, 23), (40, 18)], [(10, 24), (15, 26), (15, 24)]):
        _poly(s, pts, HAIR_D)
    _brows(s, expr, HAIR_D, thick=2)

    # écharpe rouge : col enroulé + pan qui retombe sur l'épaule
    _poly(s, [(20, 41), (40, 43), (42, 49), (36, 52), (22, 51), (17, 47)], SCARF)
    _poly(s, [(19, 46), (12, 58), (17, 60), (24, 50)], SCARF_D)
    draw_line_px(s, 22, 44, 38, 45, SCARF_L)
    draw_line_px(s, 23, 49, 36, 50, SCARF_D)
    if expr == WORRIED:
        out = add_outline(s, OUTLINE)
        _sweat(out, 47, 20)
        return out
    return add_outline(s, OUTLINE)


def _portrait_mira(expr):
    s = Image.new("RGBA", (PW, PW), (0, 0, 0, 0))
    FRECKLE = rgba("#d9906c")

    fill_ellipse(s, 15, 15, 7, 7, HAIR_MD)
    fill_ellipse(s, 15, 14, 5.5, 5.5, HAIR_M)
    put_px(s, 13, 11, HAIR_ML)
    put_px(s, 12, 12, HAIR_ML)
    _bust(s, VEST, VEST_L, VEST_D)
    _poly(s, [(22, 46), (36, 46), (33, 56), (29, 60), (25, 56)], BLOUSE)
    _poly(s, [(29, 50), (33, 47), (35, 49)], BLOUSE_D)
    fill_rect(s, 25, 40, 9, 8, SKIN_D)
    _face_base(s, SKIN, SKIN_D)
    _face_shade(s, SKIN_D)
    _eyes(s, expr, rgba("#3f8f5a"), rgba("#1f4f34"))
    fill_rect(s, 42, 33, 1, 2, SKIN_D)
    _mouth(s, expr, LIP)
    for x, y in ((23, 35), (25, 36), (40, 35), (42, 36)):
        put_px(s, x, y, FRECKLE)
    if expr == HAPPY:
        _blush(s, CHEEK, 34)

    # cheveux : calotte, mèche balayée, mèches qui encadrent la joue
    fill_ellipse_rows(s, 29, 24, 15.5, 14.5, HAIR_M, y_max=21)
    fill_ellipse(s, 22, 24, 7, 11, HAIR_M)
    _poly(s, [(22, 15), (44, 18), (45, 24), (38, 21), (30, 24), (25, 27)], HAIR_M)
    _poly(s, [(18, 28), (22, 44), (16, 40)], HAIR_M)
    _poly(s, [(44, 20), (47, 33), (43, 30)], HAIR_M)
    draw_line_px(s, 27, 17, 41, 20, HAIR_ML)
    draw_line_px(s, 19, 20, 17, 34, HAIR_MD)
    _brows(s, expr, HAIR_MD)

    # foulard vert noué : bandeau sur le crâne + nœud et pans derrière
    for x in range(14, 46):
        u = (x - 30) / 16.0
        y = int(round(15 - (1 - u * u) * 4))
        fill_rect(s, x, y, 1, 4, SCARF_G)
        put_px(s, x, y, SCARF_GL)
        put_px(s, x, y + 3, SCARF_GD)
    _poly(s, [(13, 16), (6, 22), (9, 25), (15, 20)], SCARF_G)
    _poly(s, [(14, 18), (9, 29), (13, 30), (16, 21)], SCARF_GD)
    fill_ellipse(s, 14, 17, 2.5, 2.5, SCARF_GL)
    out = add_outline(s, OUTLINE)
    if expr == WORRIED:
        _sweat(out, 47, 22)
    return out


def _portrait_orso(expr):
    s = Image.new("RGBA", (PW, PW), (0, 0, 0, 0))
    _bust(s, COAT, COAT_L, COAT_D)
    # col relevé du caban + boutons de laiton
    _poly(s, [(14, 50), (22, 42), (27, 52), (20, 58)], COAT_L)
    _poly(s, [(36, 52), (42, 42), (47, 50), (43, 57)], COAT)
    for y in (55, 60):
        put_px(s, 36, y, BRASS)
        put_px(s, 37, y, BRASS_D)
    fill_rect(s, 25, 40, 10, 8, O_SKIN_D)
    _face_base(s, O_SKIN, O_SKIN_D)
    _face_shade(s, O_SKIN_D)
    _eyes(s, expr, rgba("#5d7593"), rgba("#2f3f55"), ey=29)
    # pattes d'oie
    put_px(s, 22, 30, O_SKIN_D)
    put_px(s, 22, 32, O_SKIN_D)
    put_px(s, 41, 31, O_SKIN_D)
    # nez rond et rougeaud
    fill_ellipse(s, 42, 35, 2.5, 2.2, O_NOSE)
    put_px(s, 42, 34, rgba("#f2a88e"))
    if expr == HAPPY:
        _blush(s, rgba("#e8957e"), 35)

    # barbe blanche + moustache tombante de part et d'autre de la bouche
    _poly(s, [(19, 34), (23, 44), (30, 53), (38, 52), (43, 45), (45, 37), (40, 39), (34, 39), (25, 38)], BEARD)
    for x, y0 in ((26, 44), (31, 47), (36, 46), (40, 44)):
        draw_line_px(s, x, y0, x + 1, y0 + 4, BEARD_D)
    if expr == HAPPY:
        fill_rect(s, 35, 41, 6, 3, rgba("#6b2626"))
        fill_rect(s, 36, 43, 4, 1, rgba("#c95c5c"))
    elif expr == WORRIED:
        fill_rect(s, 37, 41, 2, 3, rgba("#6b2626"))
    else:
        fill_rect(s, 36, 42, 4, 1, BEARD_D)
    _poly(s, [(34, 37), (41, 37), (39, 40), (34, 42), (31, 42)], BEARD)
    _poly(s, [(40, 37), (44, 37), (46, 41), (44, 42), (41, 40)], BEARD)
    draw_line_px(s, 33, 41, 38, 39, BEARD_D)
    put_px(s, 44, 41, BEARD_D)
    put_px(s, 45, 41, BEARD_D)

    # bonnet de marin côtelé
    fill_ellipse_rows(s, 29, 22, 16, 14, CAP, y_max=20)
    fill_ellipse_rows(s, 25, 14, 8, 5, CAP_L, y_max=14)
    fill_rect(s, 14, 18, 32, 5, CAP_L)
    _poly(s, [(13, 18), (46, 17), (46, 23), (13, 23)], CAP_L)
    for x in range(14, 46, 2):
        draw_line_px(s, x, 18, x, 22, CAP)
    fill_rect(s, 13, 22, 33, 1, CAP_D)
    # mèches blanches aux tempes + sourcils broussailleux
    _poly(s, [(15, 23), (21, 23), (20, 30), (16, 33)], BEARD)
    draw_line_px(s, 17, 26, 17, 31, BEARD_D)
    by = 24 if expr == HAPPY else 25
    tilt = 2 if expr == WORRIED else 0  # sourcils froncés vers le haut au centre
    _poly(s, [(22, by + 1), (25, by - 1), (30, by - tilt), (31, by + 2 - tilt), (24, by + 3)], BEARD)
    _poly(s, [(35, by - tilt), (40, by - 1), (42, by + 1), (40, by + 3), (35, by + 2 - tilt)], BEARD)
    put_px(s, 27, by + 2, BEARD_D)
    put_px(s, 39, by + 2, BEARD_D)
    return add_outline(s, OUTLINE)


# ---------------------------------------------------------------- Boss : Nocturne, l'Ombre du Phare (128x128 x4)

NW = 128
N_DARK = rgba("#161b36")
N_MID = rgba("#222a50")
N_LIGHT = rgba("#33407a")
N_RIM = rgba("#6676c4")
N_RIM2 = rgba("#9eaaf0")
MASK = rgba("#ece4d4")
MASK_D = rgba("#bdb2a0")
MASK_DD = rgba("#857a6c")
MASK_HI = rgba("#fffaf0")
HOOD_IN = rgba("#04050b")
EYE_GLOW = rgba("#ffae36")
EYE_CORE = rgba("#fff3b0")
CRACK_CORE = rgba("#fff6c8")
CRACK = rgba("#ffc94d")
N_OUTLINE = rgba("#080812")


def _feather(img, bx, by, tx, ty, w, col, rim=None, bend=0.0, rim_from=0.0):
    """Plume effilée, un peu courbée : base (bx,by) de largeur w, pointe (tx,ty) ; liseré du côté éclairé."""
    dx, dy = tx - bx, ty - by
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln, dx / ln
    mx, my = bx + dx * 0.45 + nx * bend, by + dy * 0.45 + ny * bend
    pts = [(bx + nx * w * 0.5, by + ny * w * 0.5), (mx + nx * w * 0.55, my + ny * w * 0.55), (tx, ty),
           (mx - nx * w * 0.55, my - ny * w * 0.55), (bx - nx * w * 0.5, by - ny * w * 0.5)]
    _poly(img, pts, col)
    if rim is not None:
        sgn = 1 if (-0.6 * nx - 0.8 * ny) > 0 else -1  # lumière venant du haut-gauche
        e0 = (bx + sgn * nx * w * 0.4, by + sgn * ny * w * 0.4)
        e1 = (mx + sgn * nx * w * 0.45, my + sgn * ny * w * 0.45)
        segs = ((e0, e1), (e1, (tx, ty))) if rim_from < 0.45 else ((e1, (tx, ty)),)
        for (ax, ay), (cx_, cy_) in segs:
            draw_line_px(img, int(round(ax)), int(round(ay)), int(round(cx_)), int(round(cy_)), rim)


def _bez(p0, p1, p2, t):
    u = 1.0 - t
    return (u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0], u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1])


def _rot(p, o, deg):
    a = math.radians(deg)
    x, y = p[0] - o[0], p[1] - o[1]
    return (o[0] + x * math.cos(a) - y * math.sin(a), o[1] + x * math.sin(a) + y * math.cos(a))


def _wing(img, s0, c, tip, n, a0, a1, l0, l1, w0, w1, col, rim, arm_col, seed, bend, rim_from=0.0):
    """Aile : bord d'attaque en courbe de Bézier, plumes pendantes du bout vers l'épaule."""
    for i in range(n - 1, -1, -1):
        t = i / (n - 1)
        x, y = _bez(s0, c, tip, t)
        a = math.radians(a0 + (a1 - a0) * t)
        ln = l0 + (l1 - l0) * t + (hash2d(i, seed, 71) % 5 - 2)
        _feather(img, x, y, x + math.cos(a) * ln, y + math.sin(a) * ln, w0 + (w1 - w0) * t, col, rim, bend, rim_from)
    for i in range(31):
        t = i / 30
        x, y = _bez(s0, c, tip, t)
        r = 4.5 - 3.2 * t
        fill_ellipse(img, x, y, r, r, arm_col)


def _crack_path(x, y, ang, steps, seed, seg=(3, 6), spread=38):
    pts = [(x, y)]
    for i in range(steps):
        h = hash2d(i, seed, 913)
        ang += math.radians(((h % (2 * spread + 1)) - spread))
        ln = seg[0] + (h >> 8) % (seg[1] - seg[0] + 1)
        x += math.cos(ang) * ln
        y += math.sin(ang) * ln
        pts.append((x, y))
    return pts


def _seg_pixels(pts):
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for k in range(steps + 1):
            yield int(round(x0 + (x1 - x0) * k / steps)), int(round(y0 + (y1 - y0) * k / steps))


def _draw_cracks(img, paths, power, core=CRACK_CORE):
    """Fissures dorées limitées à la silhouette : halo orangé, cœur presque blanc."""
    bpx = img.copy().load()

    def inside(x, y):
        return 0 <= x < img.width and 0 <= y < img.height and bpx[x, y][3] > 200

    halo = rgba("#f08a32")
    lit = set()
    for pts in paths:
        for x, y in _seg_pixels(pts):
            lit.add((x, y))
    for x, y in sorted(lit):  # ordre fixe : sortie identique quelle que soit la version de Python
        for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1)):
            q = (x + ox, y + oy)
            if q not in lit and inside(*q):
                k = 0.55 * power + 0.15 if abs(ox) + abs(oy) == 1 else 0.3 * power
                img.putpixel(q, lerp_color(bpx[q], halo, k))
    for x, y in sorted(lit):
        if inside(x, y):
            img.putpixel((x, y), core if (power > 0.9 or hash2d(x, y, 5) % 3) else CRACK)


def _rim_light(img, col, k):
    """Liseré froid (clair de lune) sur les bords haut/gauche des zones sombres."""
    src = img.copy()
    spx = src.load()
    for y in range(img.height):
        for x in range(img.width):
            c = spx[x, y]
            if c[3] < 200 or (c[0] + c[1] + c[2]) > 330:
                continue
            up = y == 0 or spx[x, y - 1][3] < 100
            left = x == 0 or spx[x - 1, y][3] < 100
            if up or left:
                img.putpixel((x, y), lerp_color(c, col, k if up else k * 0.6))


def _wisp(img, x, y, length, phase, r0, col, core, drift):
    """Volute de fumée : chapelet de disques qui s'amincit et s'efface vers le bas."""
    for i in range(length):
        t = i / max(1, length - 1)
        cx = x + math.sin(phase + t * 3.4) * 4.0 * t + drift * t * t
        r = max(0.7, r0 * (1.0 - t * 0.8))
        a = 255 if t < 0.45 else int(255 * (1.0 - (t - 0.45) / 0.55) ** 0.8)
        fill_ellipse(img, cx, y + i, r, r * 0.8, (col[0], col[1], col[2], a))
        if t < 0.6 and i % 2 == 0:
            put_px(img, int(round(cx - r * 0.3)), y + i, (core[0], core[1], core[2], a))


def _talons(img, x, y, reach):
    """Trois serres d'os crochues ; reach > 0 : tendues vers l'avant (attaque)."""
    for k in range(3):
        bx_, by_ = x + k * 2, y + k * 3
        p0 = (bx_, by_)
        p1 = (bx_ + 4 + reach, by_ - 1 + k)
        p2 = (bx_ + 5 + reach, by_ + 5 + k - reach // 3)
        prev = None
        for i in range(9):
            t = i / 8
            px_, py_ = _bez(p0, p1, p2, t)
            q = (int(round(px_)), int(round(py_)))
            if t < 0.6:
                fill_rect(img, q[0], q[1], 2, 2, MASK_D)
                put_px(img, q[0], q[1], MASK)
            else:
                put_px(img, q[0], q[1], MASK if t < 0.9 else MASK_DD)
            prev = q
        put_px(img, prev[0], prev[1] + 1, MASK_DD)


def _nocturne_frame(f: int) -> Image.Image:
    s = Image.new("RGBA", (NW, NW), (0, 0, 0, 0))
    # (dx, dy, tête dx, tête dy, battement aile arrière, aile avant, puissance des fissures, dérive des volutes)
    dx, dy, hdx, hdy, wing_far, wing_near, power, drift = [
        (0, 0, 0, 0, 0, 0, 0.75, 0.0),
        (0, 2, 0, 1, 5, 3, 0.55, 2.0),
        (8, 3, 4, 4, 15, -8, 1.0, -7.0),
        (-4, -1, -4, -2, -3, 8, 0.45, 5.0),
    ][f]
    bx, by = 60 + dx, 66 + dy
    hx, hy = bx + 27 + hdx, by - 25 + hdy

    # Aile lointaine, déployée en arrière
    s0 = (bx + 2, by - 16)
    c = _rot((bx - 12, by - 48), s0, wing_far)
    tip = _rot((bx - 33, by - 48), s0, wing_far)
    _wing(s, s0, c, tip, 11, 98 - wing_far, 126 - wing_far, 22, 29, 9, 6, N_DARK, N_LIGHT, N_MID, seed=1, bend=2.5,
          rim_from=0.5)

    # Volutes à la place des jambes
    for i, (wx, ln, r0) in enumerate(((-12, 26, 5), (-2, 30, 6), (8, 28, 5.5), (17, 22, 4))):
        _wisp(s, bx + wx, by + 24, ln, f * 1.5 + i * 2.1, r0, N_DARK, N_LIGHT, drift)

    # Corps-cape
    fill_ellipse(s, bx + 7, by + 4, 17, 27, N_DARK)
    fill_ellipse(s, bx + 13, by - 2, 10, 17, N_MID)
    fill_ellipse(s, bx + 16, by - 8, 5, 9, N_LIGHT)

    # Bras griffu (tendu dans l'attaque)
    if f == 2:
        _wing(s, (bx + 12, by + 4), (bx + 28, by + 2), (bx + 40, by + 8), 6, 110, 90, 9, 12, 7, 5,
              N_MID, N_RIM, N_MID, seed=9, bend=1.0)
        _talons(s, bx + 39, by + 4, 5)
    else:
        _talons(s, bx + 21, by + 12 + (1 if f == 1 else 0), 0)

    # Aile proche, drapée en cape sur le devant
    s1 = (bx + 14, by - 12)
    c1 = _rot((bx - 4, by - 16), s1, wing_near)
    tip1 = _rot((bx - 26, by - 4), s1, wing_near)
    _wing(s, s1, c1, tip1, 10, 88, 128, 38, 30, 10, 8, N_MID, N_RIM, N_LIGHT, seed=3, bend=-2.0, rim_from=0.5)

    # Crête de longues plumes balayées vers l'arrière
    sway = (0, 2, -3, 4)[f]
    for i, (cx_, cy_) in enumerate(((-30, -22), (-21, -30), (-9, -32))):
        _feather(s, hx - 4, hy - 8, hx + cx_ - sway * (i + 1) // 2, hy + cy_ + sway, 9 - i, N_MID, N_RIM, bend=3)
    # Capuchon + collerette
    fill_ellipse(s, hx - 3, hy, 15, 15, N_DARK)
    fill_ellipse(s, hx - 7, hy - 6, 9, 8, N_MID)
    for i in range(5):
        _feather(s, hx - 10 + i * 4, hy + 9, hx - 16 + i * 4, hy + 20 + (i % 2) * 3, 6, N_MID, N_RIM, bend=1)
    fill_ellipse(s, hx + 2, hy + 1, 11, 12.5, HOOD_IN)

    # Masque d'os à bec crochu
    _poly(s, [(hx - 5, hy - 10), (hx + 5, hy - 10), (hx + 9, hy - 4), (hx + 8, hy + 6), (hx + 3, hy + 12),
              (hx - 4, hy + 8), (hx - 7, hy)], MASK)
    _poly(s, [(hx - 7, hy + 1), (hx - 4, hy + 8), (hx + 3, hy + 12), (hx + 1, hy + 6), (hx - 4, hy + 3)], MASK_D)
    _poly(s, [(hx + 5, hy - 3), (hx + 15, hy + 1), (hx + 20, hy + 6), (hx + 19, hy + 11), (hx + 16, hy + 8),
              (hx + 9, hy + 8), (hx + 5, hy + 5)], MASK)
    _poly(s, [(hx + 6, hy + 5), (hx + 16, hy + 7), (hx + 19, hy + 11), (hx + 15, hy + 9), (hx + 8, hy + 8)], MASK_D)
    draw_line_px(s, hx + 6, hy + 5, hx + 16, hy + 7, MASK_DD)
    draw_line_px(s, hx + 7, hy - 2, hx + 15, hy + 1, MASK_HI)
    draw_line_px(s, hx - 4, hy - 9, hx + 3, hy - 9, MASK_HI)

    # Orbites obliques + braises
    for pts, (ex, ey, ew) in (([(hx - 7, hy - 5), (hx + 2, hy - 1), (hx + 2, hy + 2), (hx - 6, hy + 1)], (hx - 4, hy - 1, 4)),
                              ([(hx + 4, hy - 2), (hx + 10, hy - 5), (hx + 10, hy - 1), (hx + 5, hy + 1)], (hx + 6, hy - 2, 3))):
        _poly(s, pts, HOOD_IN)
        if f == 3:
            draw_line_px(s, ex, ey + 1, ex + ew - 1, ey + 1, EYE_GLOW)
            continue
        fill_rect(s, ex, ey, ew, 2 if f != 2 else 3, EYE_GLOW)
        fill_rect(s, ex + 1, ey, ew - 2 if ew > 3 else 1, 1, EYE_CORE)
    # lueur des yeux sur l'os du masque
    for y in range(hy - 9, hy + 6):
        for x in range(hx - 8, hx + 12):
            c_ = s.getpixel((x, y))
            if c_ in (MASK, MASK_D, MASK_HI):
                d = min(math.hypot(x - (hx - 2), y - hy), math.hypot(x - (hx + 7), y - (hy - 1)))
                if d < 5.5:
                    s.putpixel((x, y), lerp_color(c_, rgba("#ffb050"), 0.55 * (1 - d / 5.5)))

    # Fissures d'aube : masque, poitrail, ailes
    paths = [
        [(hx - 1, hy - 10), (hx - 2, hy - 7), (hx, hy - 5)],
        [(hx - 1, hy + 2), (hx + 1, hy + 5), (hx, hy + 8), (hx + 2, hy + 11)],
        _crack_path(bx + 16, by - 6, math.radians(112), 9, 11),
        _crack_path(bx + 6, by + 8, math.radians(150), 6, 12),
        _crack_path(bx - 6, by - 20, math.radians(205), 9, 13),
        _crack_path(bx - 18, by + 6, math.radians(118), 5, 14),
        _crack_path(bx + 12, by + 16, math.radians(70), 4, 15),
    ]
    _rim_light(s, N_RIM2, 0.35)
    _draw_cracks(s, paths, power, CRACK_CORE if f != 3 else WHITE)

    out = add_outline(s, N_OUTLINE)

    for ex, ey in ((hx - 2, hy), (hx + 7, hy - 1)):
        _glow_on_empty(out, ex, ey, 9 if f == 2 else 6, EYE_GLOW, 150 if f == 2 else 90)
    for i in range(9):
        h = hash2d(i, f, 404)
        ex = bx - 34 + (h % 80)
        ey = by - 44 + ((h >> 7) % 84)
        if out.getpixel((ex, ey))[3] == 0:
            put_px(out, ex, ey, CRACK if i % 3 else CRACK_CORE)
    if f == 3:
        for i in range(5):
            h = hash2d(i, 77, 3)
            fx = bx - 36 + (h % 26)
            fy = by - 30 + ((h >> 5) % 50)
            _feather(out, fx, fy, fx - 6, fy + 3, 3, N_LIGHT, N_RIM)
    return out


def build_boss(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    sheet = Image.new("RGBA", (NW * 4, NW), (0, 0, 0, 0))
    for f in range(4):
        sheet.alpha_composite(_nocturne_frame(f), (f * NW, 0))
    sheet.save(os.path.join(out_dir, "enemy_nocturne.png"))


def build_portraits(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    for name, fn in (("kael", _portrait_kael), ("mira", _portrait_mira), ("orso", _portrait_orso)):
        sheet = Image.new("RGBA", (PW * 3, PW), (0, 0, 0, 0))
        for e in (NEUTRAL, HAPPY, WORRIED):
            sheet.alpha_composite(fn(e), (e * PW, 0))
        sheet.save(os.path.join(out_dir, f"{name}.png"))


def build_all(root: str) -> None:
    assets = os.path.join(root, "assets")
    build_npcs(os.path.join(assets, "characters"))
    build_portraits(os.path.join(assets, "portraits"))
    build_boss(os.path.join(assets, "enemies"))


if __name__ == "__main__":
    build_all(os.path.dirname(HERE))
