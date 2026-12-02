"""Décors posés sur la carte (coffre, stèle, feu de camp, échoppe, phare, faille, épave, rochers, ruines)
et fond de combat du phare."""

import math
import os

from PIL import Image, ImageDraw

from art_common import rgba, lerp_color, put_px, fill_ellipse, fill_rect, draw_line_px, add_outline, hash2d

HERE = os.path.dirname(os.path.abspath(__file__))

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
BRASS_D = rgba("#a5772a")
BRASS_HI = rgba("#fff0a0")
GOLD_GLOW = rgba("#ffd257")
MOSS_D = rgba("#2f6b36")
MOSS = rgba("#4a9947")
MOSS_L = rgba("#83d46d")
STONE_DD = rgba("#3f4452")
STONE_D = rgba("#5e6068")
STONE = rgba("#8b8d94")
STONE_L = rgba("#b3b6bd")


def poly(img, pts, col):
    ImageDraw.Draw(img).polygon([(round(x), round(y)) for x, y in pts], fill=col)


def strip(frames, w, h):
    sheet = Image.new("RGBA", (w * len(frames), h), (0, 0, 0, 0))
    for i, fr in enumerate(frames):
        sheet.alpha_composite(fr, (i * w, 0))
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
    """Teinte les pixels opaques proches d'une source de lumière (lumière qui déborde sur la pierre)."""
    for y in range(max(0, int(gy - radius)), min(img.height, int(gy + radius + 1))):
        for x in range(max(0, int(gx - radius)), min(img.width, int(gx + radius + 1))):
            c = img.getpixel((x, y))
            if c[3] < 200:
                continue
            d = math.hypot(x + 0.5 - gx, y + 0.5 - gy) / radius
            if d < 1.0:
                img.putpixel((x, y), lerp_color(c, (col[0], col[1], col[2], 255), k * (1.0 - d)))


# ---------------------------------------------------------------- Coffre (2 x 32x32)

def _chest(open_: bool) -> Image.Image:
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    fill_ellipse(img, 16, 29, 13, 3, SHADOW)
    s = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    # caisse
    fill_rect(s, 5, 17, 22, 12, WOOD)
    for y in (20, 24):
        fill_rect(s, 5, y, 22, 1, WOOD_D)
    fill_rect(s, 5, 17, 22, 1, WOOD_L)
    fill_rect(s, 5, 27, 22, 2, WOOD_D)
    fill_rect(s, 5, 18, 2, 10, WOOD_L)
    if open_:
        # couvercle basculé en arrière (revers visible) puis trésor qui déborde
        poly(s, [(5, 13), (26, 13), (24, 4), (7, 4)], WOOD_D)
        poly(s, [(7, 12), (24, 12), (22, 6), (9, 6)], WOOD_DD)
        for xa, xb in ((9, 10), (22, 21)):
            draw_line_px(s, xa, 12, xb, 5, IRON, 2)
        fill_rect(s, 5, 12, 22, 2, IRON_D)
        fill_ellipse(s, 16, 17, 10, 3, BRASS_D)
        fill_ellipse(s, 16, 16, 8.5, 2.5, BRASS)
        for x, y in ((9, 16), (12, 15), (15, 14), (18, 15), (21, 14), (23, 16)):
            put_px(s, x, y, BRASS_HI)
        fill_rect(s, 14, 13, 3, 2, rgba("#e2453c"))
        put_px(s, 14, 13, rgba("#ffb0a0"))
        tint_near(s, 16, 15, 11, rgba("#ffd257"), 0.6)
    else:
        # couvercle bombé
        fill_rect(s, 5, 11, 22, 6, WOOD)
        fill_rect(s, 6, 9, 20, 2, WOOD)
        fill_rect(s, 7, 8, 18, 1, WOOD_L)
        fill_rect(s, 6, 10, 20, 1, WOOD_HI)
        fill_rect(s, 5, 14, 22, 1, WOOD_D)
        fill_rect(s, 5, 16, 22, 1, WOOD_DD)
    # cerclages de fer + plaque de serrure en laiton
    for x in (8, 22):
        fill_rect(s, x, 17 if open_ else 8, 2, 12 if open_ else 21, IRON)
        fill_rect(s, x, 17 if open_ else 8, 1, 12 if open_ else 21, IRON_L)
    fill_rect(s, 5, 17, 22, 1, BRASS_D)
    fill_rect(s, 14, 15 if not open_ else 17, 4, 5 if not open_ else 4, BRASS)
    put_px(s, 14, 15 if not open_ else 17, BRASS_HI)
    fill_rect(s, 15, 17 if not open_ else 18, 2, 2, WOOD_DD)
    for x in (5, 25):
        fill_rect(s, x, 26, 2, 3, BRASS_D)
    img.alpha_composite(add_outline(s, OUTLINE))
    if open_:
        glow_on_empty(img, 16, 11, 15, 11, GOLD_GLOW, 140)
        for x, y, big in ((5, 6, True), (27, 4, False), (16, 1, True), (24, 9, False)):
            put_px(img, x, y, rgba("#ffffff"))
            for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                put_px(img, x + ox, y + oy, rgba("#ffe478", 220))
            if big:
                for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                    put_px(img, x + ox, y + oy, rgba("#ffe478", 120))
    return img


def build_chest(path: str) -> None:
    strip([_chest(False), _chest(True)], 32, 32).save(path)


# ---------------------------------------------------------------- Stèle de sauvegarde (4 x 32x48)

ST_DD = rgba("#36405a")
ST_D = rgba("#4f5e7a")
ST = rgba("#6d7e9b")
ST_L = rgba("#93a4be")
ST_HI = rgba("#b9c6d8")


def _sun_glyph(img, cx, cy, col, core):
    """Soleil gravé (disque + 8 rayons) fendu d'une fissure : l'emblème de l'Aube fracturée."""
    for a in range(8):
        ang = a * math.pi / 4
        for r in (4, 5) if a % 2 else (4, 5, 6):
            put_px(img, int(round(cx + math.cos(ang) * r)), int(round(cy + math.sin(ang) * r)), col)
    for y in range(cy - 2, cy + 3):
        for x in range(cx - 2, cx + 3):
            if (x - cx) ** 2 + (y - cy) ** 2 <= 5:
                put_px(img, x, y, core)


def _stele(frame: int) -> Image.Image:
    glow = (0.15, 0.55, 1.0, 0.55)[frame]
    img = Image.new("RGBA", (32, 48), (0, 0, 0, 0))
    fill_ellipse(img, 16, 45, 12, 2.6, SHADOW)
    s = Image.new("RGBA", (32, 48), (0, 0, 0, 0))
    # silhouette de menhir : pointe décalée à gauche, flancs irréguliers, éclats
    prof = [(3, 14.5, 16.5), (6, 12, 19), (9, 10.5, 20.5), (14, 9.5, 21.5), (20, 9, 22), (30, 8, 23), (44, 7, 24)]
    for y in range(3, 45):
        for (ya, la, ra), (yb, lb, rb) in zip(prof, prof[1:]):
            if ya <= y <= yb:
                k = (y - ya) / (yb - ya)
                x0 = int(round(la + (lb - la) * k))
                x1 = int(round(ra + (rb - ra) * k))
                break
        if 15 <= y <= 18:
            x1 -= 1
        if 27 <= y <= 28:
            x0 += 1
        for x in range(x0, x1 + 1):
            c = ST
            if x <= x0 + 1:
                c = ST_L
            elif x == x0 + 4 and y > 9:
                c = lerp_color(ST, ST_L, 0.5)  # arête d'une facette
            elif x >= x1 - 1:
                c = ST_DD if x == x1 else ST_D
            if y <= 7 and x <= 16:
                c = ST_HI
            n = hash2d(x, y, 61)
            if n % 47 == 0:
                c = lerp_color(c, ST_DD, 0.4)
            elif n % 59 == 0:
                c = lerp_color(c, ST_HI, 0.35)
            put_px(s, x, y, c)
    # anneau gravé autour du glyphe (interrompu) + fissure dans la pierre
    for i in range(40):
        a = i * math.tau / 40
        if i % 10 in (3, 4):
            continue
        put_px(s, int(round(16 + math.cos(a) * 8.5)), int(round(24 + math.sin(a) * 8.5)), ST_D)
    draw_line_px(s, 21, 34, 19, 37, ST_DD)
    draw_line_px(s, 19, 37, 20, 40, ST_DD)
    draw_line_px(s, 12, 7, 13, 10, ST_D)
    # glyphe : couleur selon l'intensité
    dim = rgba("#7a6a4c")
    gcol = lerp_color(dim, rgba("#ffc94d"), glow)
    gcore = lerp_color(dim, rgba("#fff6c8"), glow)
    _sun_glyph(s, 16, 24, gcol, gcore)
    draw_line_px(s, 18, 17, 15, 23, ST_DD)
    draw_line_px(s, 15, 23, 17, 26, ST_DD)
    draw_line_px(s, 17, 26, 14, 31, ST_DD)
    # petites runes sous le soleil
    for i, rx in enumerate((12, 15, 18)):
        draw_line_px(s, rx, 34, rx + 1, 36 - i % 2, lerp_color(ST_DD, gcol, glow * 0.6))
    tint_near(s, 16, 24, 9, rgba("#ffcf6a"), 0.45 * glow)
    # socle moussu
    fill_rect(s, 7, 41, 18, 4, ST_D)
    for x in range(6, 26):
        h = 1 + hash2d(x, 3, 17) % 3
        for y in range(45 - h - 1, 45):
            put_px(s, x, y, MOSS if (x + y) % 3 else MOSS_D)
        if hash2d(x, 9, 17) % 3 == 0:
            put_px(s, x, 45 - h - 2, MOSS_L)
    for x, y in ((9, 38), (10, 39), (22, 39), (21, 40), (12, 41)):
        put_px(s, x, y, MOSS)
    img.alpha_composite(add_outline(s, OUTLINE))
    if glow > 0.3:
        glow_on_empty(img, 16, 24, 13, 15, rgba("#ffd060"), int(90 * glow))
    for i in range(4):
        # étincelles qui montent pendant la pulsation
        h = hash2d(i, 3, 19)
        y = 20 - ((frame * 4 + i * 6) % 18)
        x = 7 + h % 18
        if glow > 0.3 and img.getpixel((x, y))[3] == 0:
            put_px(img, x, y, rgba("#fff3b0", int(220 * glow)))
    return img


def build_stele(path: str) -> None:
    strip([_stele(f) for f in range(4)], 32, 48).save(path)


# ---------------------------------------------------------------- Feu de camp (4 x 32x32)

FL_RED = rgba("#d8432a")
FL_ORANGE = rgba("#ff8f2a")
FL_YELLOW = rgba("#ffd34a")
FL_CORE = rgba("#fff6c4")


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


def build_campfire(path: str) -> None:
    strip([_campfire(f) for f in range(4)], 32, 32).save(path)


# ---------------------------------------------------------------- Échoppe (2 x 64x64 : arrière / avant)

AWN_RED = rgba("#c8443a")
AWN_RED_D = rgba("#8f2b27")
AWN_CREAM = rgba("#f4e6c8")
AWN_CREAM_D = rgba("#d6c29f")


def _stall_back() -> Image.Image:
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    fill_ellipse(img, 32, 61, 31, 3, SHADOW)
    s = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    # poteaux arrière + planches du fond
    for x in (6, 55):
        fill_rect(s, x, 12, 3, 48, WOOD_D)
        fill_rect(s, x, 12, 1, 48, WOOD)
    fill_rect(s, 9, 16, 46, 26, WOOD_DD)
    for y in range(18, 42, 5):
        fill_rect(s, 9, y, 46, 1, rgba("#33200f"))
    # étagère et bocaux (sur les côtés : la tête du marchand occupe le centre)
    fill_rect(s, 9, 29, 46, 2, WOOD_L)
    fill_rect(s, 9, 31, 46, 1, WOOD_D)
    jars = [(12, rgba("#7fc6c0")), (17, rgba("#e3b65a")), (45, rgba("#c96b8a")), (50, rgba("#9cc76a"))]
    for x, col in jars:
        fill_rect(s, x, 23, 4, 6, col)
        fill_rect(s, x, 22, 4, 1, WOOD)
        put_px(s, x, 24, rgba("#ffffff"))
        fill_rect(s, x + 3, 24, 1, 5, lerp_color(col, rgba("#000000"), 0.3))
    for x, col in ((13, rgba("#e8d8b0")), (48, rgba("#d9a04a"))):
        fill_rect(s, x, 34, 5, 4, col)
        fill_rect(s, x, 34, 5, 1, lerp_color(col, rgba("#ffffff"), 0.4))
    # auvent rayé rouge/crème en pente, bord festonné
    for y in range(2, 15):
        t = (y - 2) / 12.0
        x0 = int(round(5 - t * 5))
        x1 = int(round(58 + t * 5))
        for x in range(x0, x1 + 1):
            u = (x - 32) / (27.0 + t * 5.0)
            stripe = int(math.floor((u + 1.0) * 6.0)) % 2
            c = AWN_RED if stripe == 0 else AWN_CREAM
            if y <= 3:
                c = lerp_color(c, rgba("#ffffff"), 0.25)
            elif y >= 12:
                c = AWN_RED_D if stripe == 0 else AWN_CREAM_D
            put_px(s, x, y, c)
    for i in range(12):
        cx = 2.7 + i * 5.35
        fill_ellipse(s, cx, 15, 2.7, 2.4, AWN_RED if i % 2 == 0 else AWN_CREAM)
    fill_rect(s, 0, 2, 64, 1, AWN_RED_D)
    img.alpha_composite(add_outline(s, OUTLINE))
    return img


def _bottle(s, x, y, col):
    fill_rect(s, x + 1, y, 2, 2, rgba("#b08a5a"))
    fill_rect(s, x + 1, y + 2, 2, 1, rgba("#d8e4ec"))
    fill_rect(s, x, y + 3, 4, 5, col)
    put_px(s, x, y + 4, rgba("#ffffff"))
    fill_rect(s, x + 3, y + 4, 1, 4, lerp_color(col, rgba("#000000"), 0.35))


def _stall_front() -> Image.Image:
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    s = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    # poteaux avant, du sol à l'auvent
    for x in (1, 59):
        fill_rect(s, x, 13, 4, 49, WOOD)
        fill_rect(s, x, 13, 1, 49, WOOD_L)
        fill_rect(s, x + 3, 13, 1, 49, WOOD_D)
    # comptoir : plateau clair (y 40-43) puis façade en planches jusqu'à y 60
    fill_rect(s, 3, 40, 58, 4, WOOD_L)
    fill_rect(s, 3, 40, 58, 1, WOOD_HI)
    fill_rect(s, 3, 44, 58, 1, WOOD_DD)
    fill_rect(s, 4, 45, 56, 16, WOOD)
    for x in range(4, 60, 7):
        fill_rect(s, x, 45, 1, 16, WOOD_D)
        put_px(s, x + 3, 47 + hash2d(x, 1, 3) % 10, WOOD_D)
    fill_rect(s, 4, 59, 56, 2, WOOD_D)
    # nappe turquoise et écusson pièce au centre
    poly(s, [(20, 45), (44, 45), (42, 55), (32, 58), (22, 55)], rgba("#2a8a86"))
    poly(s, [(20, 45), (44, 45), (43, 47), (21, 47)], rgba("#4bb4aa"))
    fill_ellipse(s, 32, 51, 3.5, 3.5, BRASS)
    fill_ellipse(s, 32, 51, 2, 2, BRASS_D)
    put_px(s, 31, 49, BRASS_HI)
    # marchandises : fioles à gauche, pommes et balance à droite (le centre reste dégagé)
    _bottle(s, 6, 32, rgba("#e2453c"))
    _bottle(s, 11, 33, rgba("#4a8fe0"))
    _bottle(s, 16, 32, rgba("#55c46a"))
    fill_rect(s, 41, 37, 10, 3, WOOD_D)
    fill_rect(s, 41, 37, 10, 1, WOOD)
    for i, (ax, ay) in enumerate(((42, 34), (45, 34), (48, 34), (43.5, 31.5), (46.5, 31.5))):
        fill_ellipse(s, ax + 1.5, ay + 1.5, 1.6, 1.6, rgba("#d8382e") if i != 3 else rgba("#8cc84a"))
        put_px(s, int(ax + 1), int(ay + 1), rgba("#ff9a8a") if i != 3 else rgba("#c8f08a"))
    fill_rect(s, 55, 28, 1, 12, BRASS_D)
    fill_rect(s, 52, 28, 7, 1, BRASS)
    fill_rect(s, 51, 31, 3, 1, BRASS)
    fill_rect(s, 57, 32, 3, 1, BRASS)
    put_px(s, 52, 29, BRASS_D)
    put_px(s, 52, 30, BRASS_D)
    put_px(s, 58, 29, BRASS_D)
    put_px(s, 58, 30, BRASS_D)
    put_px(s, 58, 31, BRASS_D)
    fill_rect(s, 53, 39, 5, 1, BRASS_D)
    img.alpha_composite(add_outline(s, OUTLINE))
    return img


def build_stall(path: str) -> None:
    strip([_stall_back(), _stall_front()], 64, 64).save(path)


# ---------------------------------------------------------------- Phare (2 x 64x128 : éteint / allumé)

LH_DD = rgba("#3c4556")
LH_D = rgba("#57637a")
LH = rgba("#7b889e")
LH_L = rgba("#a3afc2")
LH_HI = rgba("#c4cede")
BAND = rgba("#a5564c")
BAND_D = rgba("#7a3c36")
BAND_L = rgba("#c27a6c")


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


def build_lighthouse(path: str) -> None:
    strip([_lighthouse(False), _lighthouse(True)], 64, 128).save(path)


# ---------------------------------------------------------------- Faille (6 x 48x64)

RIFT_CORE = rgba("#06030c")
RIFT_V = rgba("#2a0f4a")
RIFT_V2 = rgba("#4d1d80")
RIFT_EDGE = rgba("#ffb43c")
RIFT_RIM = rgba("#fff2b0")
SHARD = rgba("#ffb08a")
SHARD_L = rgba("#ffe0c8")
SHARD_D = rgba("#c0685a")


def _rift_edges(top, bottom, width, frame):
    """Bords gauche/droit de la faille : points de contrôle tous les 4 px, reliés en lignes brisées (verre cassé)."""
    ctrl = []
    for k, y in enumerate(range(top, bottom + 1, 4)):
        t = (y - top) / (bottom - top)
        base = width * math.sin(math.pi * t) ** 0.8
        flick = frame // 2 if 2 <= k <= 9 else 0  # quelques arêtes bougent un peu : vacillement
        jl = ((hash2d(k, flick, 7) % 7) - 3) * 0.55
        jr = ((hash2d(k, flick, 8) % 7) - 3) * 0.55
        sway = math.sin(y * 0.19 + 0.6) * 1.6
        ctrl.append((y, 24 + sway - max(0.0, base + jl), 24 + sway + max(0.0, base + jr)))
    ctrl[0] = (top, 24 + math.sin(top * 0.19 + 0.6) * 1.6, 24 + math.sin(top * 0.19 + 0.6) * 1.6)
    ctrl[-1] = (ctrl[-1][0], (ctrl[-1][1] + ctrl[-1][2]) / 2, (ctrl[-1][1] + ctrl[-1][2]) / 2)
    edges = {}
    for (ya, la, ra), (yb, lb, rb) in zip(ctrl, ctrl[1:]):
        for y in range(ya, yb + 1):
            k = (y - ya) / (yb - ya)
            edges[y] = (la + (lb - la) * k, ra + (rb - ra) * k)
    return edges


def _shard(img, x, y, size, tilt, behind):
    """Éclat de cristal facetté (losange allongé) ; plus terne quand il passe derrière la faille."""
    s = Image.new("RGBA", (12, 14), (0, 0, 0, 0))
    h = 3 + size
    for dy in range(-h, h + 1):
        w = int(round((size + 0.6) * (1.0 - abs(dy) / (h + 0.4))))
        for dx in range(-w, w + 1):
            c = SHARD_L if dx < 0 and dy <= 0 else (SHARD if dx <= 0 else SHARD_D)
            if dx == 0 and dy < 0:
                c = rgba("#fff6ec")
            s.putpixel((6 + dx, 7 + dy), c)
    s = add_outline(s, rgba("#5a2440"))
    if tilt:
        s = s.transpose(Image.FLIP_LEFT_RIGHT)
    if behind:
        px = s.load()
        for yy in range(s.height):
            for xx in range(s.width):
                c = px[xx, yy]
                if c[3]:
                    px[xx, yy] = lerp_color(c, (42, 15, 74, c[3]), 0.45)
    img.alpha_composite(s, (x - 6, y - 7))


def _fracture(frame: int) -> Image.Image:
    img = Image.new("RGBA", (48, 64), (0, 0, 0, 0))
    ph = frame * math.tau / 6
    pulse = 0.5 + 0.5 * math.sin(ph)
    fill_ellipse(img, 24, 59.5, 12 + pulse, 2.8, rgba("#12061f", 120))
    fill_ellipse(img, 24, 59.5, 7, 1.6, rgba("#05020a", 140))

    top, bottom = 4, 52
    edges = _rift_edges(top, bottom, 6.8 + pulse * 0.8, frame)
    orbit = [(ph + i * math.tau / 3, (1, 2, 1)[i]) for i in range(3)]

    def orbit_pos(a, i):
        return 24 + math.cos(a) * 17, 30 + math.sin(a) * 5 - (i - 1) * 10

    for i, (a, size) in enumerate(orbit):
        if math.sin(a) < 0:
            x, y = orbit_pos(a, i)
            _shard(img, int(round(x)), int(round(y)), size, i % 2 == 1, True)

    # halo orangé qui suit les bords
    for y in range(top - 3, bottom + 4):
        for x in range(4, 44):
            ey = edges.get(min(max(y, top), bottom))
            d = max(ey[0] - (x + 0.5), (x + 0.5) - ey[1])
            if y < top or y > bottom:
                d = max(d, abs(y - (top if y < top else bottom)) * 1.5)
            if 0 < d < 4.5:
                a = int((95 + pulse * 80) * (1.0 - d / 4.5) ** 1.6)
                put_px(img, x, y, rgba("#ff7a2a", a))
    # fissures franches qui partent des bords (certaines s'éteignent d'une frame à l'autre)
    for k in range(6):
        h = hash2d(k, 11, 5)
        if (h + frame) % 5 == 0:
            continue
        y0 = top + 8 + (h % (bottom - top - 16))
        side = -1 if k % 2 else 1
        x0 = edges[y0][0] if side < 0 else edges[y0][1]
        pts = [(x0, y0)]
        ang = (-0.5 - (h >> 4) % 5 * 0.12) if side > 0 else (math.pi + 0.5 + (h >> 4) % 5 * 0.12)
        for j in range(2):
            hh = hash2d(k, j, 9)
            ang += math.radians((hh % 51) - 25)
            ln = 3 + hh % 2
            pts.append((pts[-1][0] + math.cos(ang) * ln, pts[-1][1] + math.sin(ang) * ln))
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            draw_line_px(img, int(round(xa)), int(round(ya)), int(round(xb)), int(round(yb)), rgba("#ff9a3a", 150), 3)
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            draw_line_px(img, int(round(xa)), int(round(ya)), int(round(xb)), int(round(yb)), rgba("#fff2b0"))
    # la faille : bord or, liseré presque blanc, violet profond, cœur noir piqué d'étoiles
    rim = 2 if pulse > 0.7 else 1
    for y in range(top, bottom + 1):
        l, r = edges[y]
        if r - l < 0.6:
            put_px(img, int(l), y, RIFT_RIM)
            continue
        xl, xr = int(math.floor(l)), int(math.ceil(r)) - 1
        for x in range(xl, xr + 1):
            dist = min(x - xl, xr - x)
            if dist == 0:
                col = RIFT_EDGE
            elif dist <= rim:
                col = RIFT_RIM
            elif dist <= rim + 1:
                col = RIFT_V2
            elif dist <= rim + 2:
                col = RIFT_V
            else:
                col = RIFT_CORE
                n = hash2d(x, y, 33 + frame // 2)
                if n % 17 == 0:
                    col = rgba("#b88cff")
                elif n % 9 == 0:
                    col = rgba("#1c0b33")
            put_px(img, x, y, col)
    for y in (top - 1, top - 2, bottom + 1, bottom + 2):
        x = (edges[top][0] if y < top else edges[bottom][0])
        put_px(img, int(x), y, RIFT_EDGE if abs(y - (top if y < top else bottom)) == 1 else rgba("#ffb43c", 140))
    for i, (a, size) in enumerate(orbit):
        if math.sin(a) >= 0:
            x, y = orbit_pos(a, i)
            _shard(img, int(round(x)), int(round(y)), size, i % 2 == 1, False)
    for k in range(5):
        h = hash2d(k, frame, 21)
        x = 6 + h % 36
        y = 4 + (h >> 6) % 52
        if img.getpixel((x, y))[3] == 0:
            put_px(img, x, y, rgba("#ffe7a0", 120 + (h % 100)))
    return img


def build_fracture(path: str) -> None:
    strip([_fracture(f) for f in range(6)], 48, 64).save(path)


# ---------------------------------------------------------------- Épave (3 x 64x48)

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


def build_wreck(path: str) -> None:
    strip([_wreck_hull(), _wreck_mast(), _wreck_cargo()], 64, 48).save(path)


# ---------------------------------------------------------------- Rochers (2 x 32x32)

def _boulder(s, cx, cy, rx, ry, seed, moss=True):
    for y in range(int(cy - ry - 1), int(cy + ry + 2)):
        for x in range(int(cx - rx - 1), int(cx + rx + 2)):
            dx = (x + 0.5 - cx) / rx
            dy = (y + 0.5 - cy) / ry
            ang = math.atan2(dy, dx)
            bump = 1.0 + 0.06 * math.sin(ang * 2 + seed) + 0.04 * math.sin(ang * 3 + seed * 1.7)
            r = math.hypot(dx, dy)
            if r > bump or dy > 0.8:
                continue
            light = -dx * 0.6 - dy * 0.8
            if light > 0.45:
                c = STONE_L
            elif light > -0.1:
                c = STONE
            elif light > -0.55:
                c = STONE_D
            else:
                c = STONE_DD
            if hash2d(x, y, seed) % 13 == 0:
                c = lerp_color(c, STONE_DD, 0.3)
            put_px(s, x, y, c)
    draw_line_px(s, int(cx + rx * 0.1), int(cy - ry * 0.1), int(cx + rx * 0.35), int(cy + ry * 0.5), STONE_DD)
    if moss:
        for y in range(int(cy - ry - 1), int(cy)):
            for x in range(int(cx - rx), int(cx + rx * 0.6)):
                if s.getpixel((x, y))[3] > 0 and (s.getpixel((x, y - 1))[3] == 0 or s.getpixel((x, y - 2))[3] == 0 or
                                                  hash2d(x, y, seed + 5) % 3 == 0 and y < cy - ry * 0.5):
                    put_px(s, x, y, MOSS if hash2d(x, y, 4) % 4 else MOSS_L)
                    if hash2d(x, y, 8) % 5 == 0:
                        put_px(s, x, y + 1, MOSS_D)


def _rock(v: int) -> Image.Image:
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    s = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    if v == 0:
        fill_ellipse(img, 16, 28, 13, 3, SHADOW)
        _boulder(s, 16, 20, 11.5, 8.5, 3)
    else:
        fill_ellipse(img, 16, 28, 14, 3, SHADOW)
        _boulder(s, 12, 22, 8, 6, 7)
        _boulder(s, 23, 25, 5, 3.6, 11, moss=False)
        for x, y in ((7, 28), (8, 28), (27, 29)):
            put_px(s, x, y, MOSS)
    img.alpha_composite(add_outline(s, OUTLINE))
    return img


def build_rock(path: str) -> None:
    strip([_rock(0), _rock(1)], 32, 32).save(path)


# ---------------------------------------------------------------- Ruines (2 x 32x64)

RU_D = rgba("#6f6a64")
RU = rgba("#a39b8e")
RU_L = rgba("#c9c1b2")
RU_HI = rgba("#e2dccf")
RU_DD = rgba("#4f4b47")


def _column_shaft(s, x0, x1, y0, y1):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            fl = (x - x0) % 4
            c = (RU_L, RU, RU, RU_D)[fl]
            if x == x0:
                c = RU_HI
            elif x >= x1 - 1:
                c = RU_DD if x == x1 else RU_D
            if hash2d(x, y, 13) % 17 == 0:
                c = lerp_color(c, RU_DD, 0.3)
            put_px(s, x, y, c)


def _plinth(s):
    fill_rect(s, 5, 54, 22, 7, RU)
    fill_rect(s, 5, 54, 22, 2, RU_L)
    fill_rect(s, 5, 59, 22, 2, RU_D)
    fill_rect(s, 7, 51, 18, 3, RU_L)
    fill_rect(s, 7, 53, 18, 1, RU_D)


def _ruin(v: int) -> Image.Image:
    img = Image.new("RGBA", (32, 64), (0, 0, 0, 0))
    fill_ellipse(img, 16, 61, 13, 2.6, SHADOW)
    s = Image.new("RGBA", (32, 64), (0, 0, 0, 0))
    _plinth(s)
    if v == 0:
        _column_shaft(s, 9, 22, 22, 50)
        # cassure en dents de scie
        for x in range(9, 23):
            cut = 22 + (hash2d(x, 0, 51) % 5) + (2 if x > 17 else 0) + (3 if x > 20 else 0)
            for y in range(20, cut):
                s.putpixel((x, y), (0, 0, 0, 0))
            put_px(s, x, cut, RU_HI)
        draw_line_px(s, 14, 30, 16, 38, RU_DD)
        draw_line_px(s, 16, 38, 15, 44, RU_DD)
        # gravats au pied
        for x, y, r in ((4, 60, 2.2), (27, 60, 1.8), (25, 58, 1.4)):
            fill_ellipse(s, x, y, r, r * 0.8, RU)
            put_px(s, int(x), int(y - 1), RU_L)
        # lierre grimpant
        stem = [(10, 60), (11, 54), (10, 48), (12, 42), (11, 36), (13, 31), (15, 27)]
        for (xa, ya), (xb, yb) in zip(stem, stem[1:]):
            draw_line_px(s, xa, ya, xb, yb, MOSS_D)
        for i, (x, y) in enumerate(stem[1:] + [(17, 46), (19, 40), (20, 52)]):
            side = -1 if i % 2 else 1
            put_px(s, x + side, y, MOSS)
            put_px(s, x + side * 2, y, MOSS)
            put_px(s, x + side, y - 1, MOSS_L)
            put_px(s, x + side * 2, y + 1, MOSS_D)
        draw_line_px(s, 12, 44, 17, 46, MOSS_D)
        draw_line_px(s, 17, 46, 20, 52, MOSS_D)
        draw_line_px(s, 17, 46, 19, 40, MOSS_D)
    else:
        _column_shaft(s, 9, 22, 12, 50)
        # chapiteau à volutes
        fill_rect(s, 6, 8, 20, 4, RU)
        fill_rect(s, 6, 8, 20, 1, RU_HI)
        fill_rect(s, 6, 11, 20, 1, RU_D)
        fill_rect(s, 5, 4, 22, 4, RU_L)
        fill_rect(s, 5, 4, 22, 1, RU_HI)
        fill_rect(s, 5, 7, 22, 1, RU_D)
        for x in (6, 23):
            fill_ellipse(s, x + 1.5, 10, 2, 2, RU_D)
            put_px(s, x + 1, 10, RU_L)
        fill_rect(s, 8, 12, 16, 1, RU_DD)
        # glyphe solaire très atténué gravé dans le fût
        faint = lerp_color(RU, rgba("#f2c45c"), 0.55)
        faint_core = lerp_color(RU, rgba("#ffe08a"), 0.7)
        for a in range(8):
            ang = a * math.pi / 4
            put_px(s, int(round(16 + math.cos(ang) * 4)), int(round(31 + math.sin(ang) * 4)), faint)
        fill_ellipse(s, 16, 31, 2, 2, faint_core)
        draw_line_px(s, 17, 26, 15, 31, RU_D)
        draw_line_px(s, 15, 31, 17, 36, RU_D)
        for y in (18, 44):
            fill_rect(s, 9, y, 14, 1, RU_D)
        put_px(s, 10, 48, MOSS)
        put_px(s, 11, 49, MOSS_L)
        put_px(s, 21, 49, MOSS)
    img.alpha_composite(add_outline(s, OUTLINE))
    return img


def build_ruin(path: str) -> None:
    strip([_ruin(0), _ruin(1)], 32, 64).save(path)


# ---------------------------------------------------------------- Fond de combat : falaise du phare (480x270)

def build_battle_bg_lighthouse(path: str) -> None:
    w, h = 480, 270
    horizon = 132
    bg = Image.new("RGBA", (w, h), (0, 0, 0, 255))
    px = bg.load()

    # Ciel : indigo profond -> violet -> rose -> fine ligne d'aube ambrée
    stops = [(0.0, rgba("#0e0b26")), (0.45, rgba("#26184e")), (0.75, rgba("#4c2766")),
             (0.92, rgba("#8e3d6a")), (1.0, rgba("#e07a4a"))]
    for y in range(horizon):
        t = y / float(horizon - 1)
        for i in range(len(stops) - 1):
            if stops[i][0] <= t <= stops[i + 1][0]:
                k = (t - stops[i][0]) / (stops[i + 1][0] - stops[i][0])
                base = lerp_color(stops[i][1], stops[i + 1][1], k)
                break
        for x in range(w):
            dith = 0.03 if (x + y) % 2 == 0 else -0.03
            px[x, y] = lerp_color(base, stops[min(len(stops) - 1, i + 1)][1], max(0.0, dith))
    # étoiles
    for i in range(70):
        n = hash2d(i, 1, 2026)
        x = n % w
        y = (n >> 9) % int(horizon * 0.62)
        a = 120 + (n >> 3) % 135
        col = rgba("#fffbe6", a) if n % 3 else rgba("#bcd0ff", a)
        put_px(bg, x, y, col)
        if n % 11 == 0:
            for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                put_px(bg, x + ox, y + oy, rgba("#d8e4ff", 90))
    # nuages bas en longues nappes, ourlés d'ambre par dessous
    for cx, cy, rw in ((80, 102, 64), (215, 116, 84), (372, 96, 50), (300, 122, 40)):
        cloud = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        for k in range(7):
            ox = (k - 3) * rw * 0.26
            fill_ellipse(cloud, cx + ox, cy - (2 if k % 3 == 1 else 0), rw * 0.24 + (k % 2) * 4, 3.6 + (k % 3), rgba("#2e1d4e"))
        cpx = cloud.load()
        for y in range(cy - 10, cy + 8):
            for x in range(max(0, int(cx - rw - 10)), min(w, int(cx + rw + 10))):
                if cpx[x, y][3] and y + 1 < h and not cpx[x, y + 1][3]:
                    cpx[x, y] = rgba("#f0a060")
                    if y - 1 >= 0 and cpx[x, y - 1][3]:
                        cpx[x, y - 1] = rgba("#9a4a6a")
                elif cpx[x, y][3] and y >= 1 and not cpx[x, y - 1][3]:
                    cpx[x, y] = rgba("#3e2a62")
        bg.alpha_composite(cloud)
    px = bg.load()
    # lueur d'aube et ligne d'horizon fendue
    for y in range(horizon - 26, horizon):
        t = (y - (horizon - 26)) / 26.0
        for x in range(w):
            glow = math.exp(-((x - 236) / 170.0) ** 2) * t * t
            px[x, y] = lerp_color(px[x, y], rgba("#ffb45a"), glow * 0.55)
    for x in range(w):
        put_px(bg, x, horizon - 1, rgba("#ffc25a"))
        put_px(bg, x, horizon - 2, rgba("#ff9a4a", 160))
    # l'horizon se fend : courtes fêlures anguleuses qui montent dans le ciel, avec des ramifications
    def crack(x0, y0, ang, n, seed, seg):
        pts = [(x0, y0)]
        for j in range(n):
            hh = hash2d(seed, j, 51)
            ang += math.radians((hh % 81) - 40)
            ang = max(-math.pi + 0.35, min(-0.35, ang))
            pts.append((pts[-1][0] + math.cos(ang) * seg, pts[-1][1] + math.sin(ang) * seg))
        return pts

    cracks = []
    for k, (x0, n) in enumerate(((168, 3), (236, 5), (252, 3), (318, 3))):
        main = crack(x0, horizon - 2, -math.pi / 2 + (k - 1.5) * 0.2, n, k, 4)
        cracks.append(main)
        cracks.append(crack(main[2][0], main[2][1], -math.pi / 2 + (0.7 if k % 2 else -0.7), 2, k + 10, 3))
    for pts in cracks:
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            draw_line_px(bg, int(xa), int(ya), int(xb), int(yb), rgba("#ff8a4a", 70), 3)
    for pts in cracks:
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            draw_line_px(bg, int(xa), int(ya), int(xb), int(yb), rgba("#ffe39a"))

    # Promontoire lointain + phare éteint, en silhouette à droite
    for x in range(360, w):
        top = horizon - int(10 + 14 * math.sin((x - 360) / 120.0 * math.pi * 0.8) + (hash2d(x // 3, 0, 9) % 3))
        for y in range(top, horizon):
            px[x, y] = rgba("#1a1330")
        put_px(bg, x, top, rgba("#4a2f55"))
    lx, base_y = 426, horizon - 22
    for y in range(base_y - 56, base_y):
        t = (y - (base_y - 56)) / 56.0
        half = int(round(5 + t * 3))
        for x in range(lx - half, lx + half + 1):
            px[x, y] = rgba("#151026")
        put_px(bg, lx - half, y, rgba("#5a3a5e"))
    fill_rect(bg, lx - 8, base_y - 58, 17, 2, rgba("#151026"))
    fill_rect(bg, lx - 5, base_y - 66, 11, 8, rgba("#151026"))
    for x in range(lx - 4, lx + 5, 3):
        fill_rect(bg, x, base_y - 65, 2, 6, rgba("#2a2140"))
    fill_ellipse(bg, lx, base_y - 68, 6, 3, rgba("#151026"))
    put_px(bg, lx, base_y - 72, rgba("#151026"))
    put_px(bg, lx - 5, base_y - 66, rgba("#5a3a5e"))

    # Mer sombre avec reflets dorés
    cliff_edge = 158
    for y in range(horizon, cliff_edge + 8):
        t = (y - horizon) / float(cliff_edge + 8 - horizon)
        base = lerp_color(rgba("#241a46"), rgba("#141030"), t)
        for x in range(w):
            wave = math.sin(x * 0.09 + y * 0.8) + math.sin(x * 0.031 - y * 0.5)
            c = base
            if wave > 1.5:
                c = lerp_color(base, rgba("#3a2d66"), 0.6)
            glint = math.exp(-((x - 236) / (60.0 + t * 90)) ** 2)
            if hash2d(x // 3, y, 77) % 9 == 0 and glint > 0.15 and (y - horizon) % 3 != 2:
                c = lerp_color(c, rgba("#ffc25a"), min(1.0, glint * 1.2))
            px[x, y] = c

    # Plateau rocheux au sommet de la falaise
    rock_top = rgba("#3d3550")
    rock_bot = rgba("#221d30")
    for y in range(cliff_edge - 6, h):
        t = max(0.0, (y - cliff_edge) / float(h - cliff_edge))
        base = lerp_color(rock_top, rock_bot, t)
        for x in range(w):
            edge = cliff_edge + int(3 * math.sin(x * 0.05) + 2 * math.sin(x * 0.13 + 1.0)) + (hash2d(x // 4, 0, 3) % 3)
            if y < edge:
                continue
            c = base
            n = hash2d(x, y, 512)
            if y <= edge + 1:
                c = rgba("#7a5a78") if y == edge else rgba("#5a4566")
            elif n % 17 == 0:
                c = lerp_color(base, rgba("#6a6084"), 0.35)
            elif n % 13 == 0:
                c = lerp_color(base, rgba("#120e1c"), 0.3)
            px[x, y] = c
    # strates de roche : longues lignes douces, éclairées par le haut
    for i in range(18):
        n = hash2d(i, 9, 31)
        x0 = n % w
        y0 = cliff_edge + 14 + (n >> 9) % (h - cliff_edge - 18)
        ln = 18 + (n >> 4) % 30
        for x in range(x0, min(w, x0 + ln)):
            y = y0 + int(round(math.sin((x - x0) * 0.15) * 1.2))
            put_px(bg, x, y, rgba("#151120"))
            put_px(bg, x, y - 1, rgba("#4a4262"))
    # affleurements rocheux anguleux qui encadrent la scène au bord de la falaise
    outcrops = [
        ([(0, 176), (0, 146), (9, 139), (22, 142), (31, 151), (44, 156), (56, 166), (40, 172)],
         [(0, 146), (9, 139), (22, 142), (16, 148), (4, 150)]),
        ([(480, 178), (480, 144), (468, 138), (452, 141), (440, 150), (426, 155), (414, 166), (436, 174)],
         [(480, 144), (468, 138), (452, 141), (458, 147), (474, 149)]),
    ]
    for body, top in outcrops:
        poly(bg, body, rgba("#221c31"))
        poly(bg, top, rgba("#4a3f60"))
        for (xa, ya), (xb, yb) in zip(top[:3], top[1:3]):
            draw_line_px(bg, xa, ya, xb, yb, rgba("#7a6488"))
        for k in range(3):
            n = hash2d(k, len(body), 9)
            x0 = body[2][0] + (n % 20) * (1 if body[0][0] == 0 else -1)
            draw_line_px(bg, x0, 152 + k * 5, x0 + (6 if body[0][0] == 0 else -6), 156 + k * 5, rgba("#151120"))
    # fines fissures d'aube qui luisent dans le sol
    for k, (x0, y0) in enumerate(((60, 236), (402, 222), (150, 252), (330, 258))):
        pts = [(x0, y0)]
        ang = 0.0 if k % 2 == 0 else math.pi
        for j in range(5):
            hh = hash2d(k, j, 61)
            ang += math.radians((hh % 61) - 30)
            pts.append((pts[-1][0] + math.cos(ang) * 5, pts[-1][1] + math.sin(ang) * 2))
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            draw_line_px(bg, int(xa), int(ya), int(xb), int(yb), rgba("#ff9a4a", 90), 3)
            draw_line_px(bg, int(xa), int(ya), int(xb), int(yb), rgba("#ffcf6a"))
    # touffes d'herbe rase battue par le vent
    for x in range(8, w - 8, 13):
        n = hash2d(x, 88, 33)
        gy = cliff_edge + 8 + (n % 14)
        for dx in (-2, 0, 2):
            draw_line_px(bg, x + dx, gy + 4, x + dx + 2, gy, rgba("#2e4a4a"), 1)
        put_px(bg, x + 2, gy, rgba("#5a7a6a"))
    # arène : dalle de pierre usée, même cadrage que les autres fonds
    fill_ellipse(bg, w * 0.5, 184, 198, 22, rgba("#1f1a2c"))
    fill_ellipse(bg, w * 0.5, 183, 184, 17, rgba("#4a4262"))
    fill_ellipse(bg, w * 0.5, 182, 168, 12, rgba("#554c70"))
    # joints de dalles (lignes brisées) et usure
    for i in range(14):
        n = hash2d(i, 41, 7)
        x0 = 90 + n % 300
        y0 = 172 + (n >> 8) % 20
        x1 = x0 + ((n >> 3) % 2 * 2 - 1) * (6 + (n >> 5) % 10)
        y1 = y0 + 3 + (n >> 11) % 4
        if ((x0 - 240) / 180.0) ** 2 + ((y0 - 183) / 15.0) ** 2 < 0.85:
            draw_line_px(bg, x0, y0, x1, y1, rgba("#2e2840"))
    for i in range(40):
        n = hash2d(i, 77, 19)
        x = 76 + (n % 328)
        y = 170 + ((n >> 4) % 26)
        if ((x - 240) / 184.0) ** 2 + ((y - 183) / 17.0) ** 2 < 0.9:
            put_px(bg, x, y, rgba("#3c3552"))
            put_px(bg, x + 1, y, rgba("#6f6590"))
    for x in range(58, 423):
        # liseré chaud sur le bord lointain de l'arène (l'aube rase le plateau)
        y = 183 - int(17 * math.sqrt(max(0.0, 1 - ((x - 240) / 184.0) ** 2)))
        put_px(bg, x, y, lerp_color(rgba("#8a6a80"), rgba("#e0a070"), math.exp(-((x - 236) / 120.0) ** 2)))
    bg.save(path)


# ----------------------------------------------------------------

def build_all(root: str) -> None:
    assets = os.path.join(root, "assets")
    props = os.path.join(assets, "props")
    os.makedirs(props, exist_ok=True)
    build_chest(os.path.join(props, "chest.png"))
    build_stele(os.path.join(props, "stele.png"))
    build_campfire(os.path.join(props, "campfire.png"))
    build_stall(os.path.join(props, "stall.png"))
    build_lighthouse(os.path.join(props, "lighthouse.png"))
    build_fracture(os.path.join(props, "fracture.png"))
    build_wreck(os.path.join(props, "wreck.png"))
    build_rock(os.path.join(props, "rock.png"))
    build_ruin(os.path.join(props, "ruin.png"))
    build_battle_bg_lighthouse(os.path.join(assets, "battle_bg_lighthouse.png"))


if __name__ == "__main__":
    build_all(os.path.dirname(HERE))
