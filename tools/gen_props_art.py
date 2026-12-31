"""Décors du lot A (communs, quai, néons) : bandes assets/props/<id>.png ancrées en bas au centre."""

import math
import os

import numpy as np
from PIL import Image

from art_common import (
    CONCRETE, CORAL, CYAN, GOLD, GREEN, INK, MAGENTA, NIGHT, ORANGE, RED, RUST, SHADOW, STEEL, VIOLET, WHITE,
    add_outline, draw_line_px, fill_ellipse, fill_rect, hash2d, lerp_color, paint_grid, poly, put_px, rgba, strip,
)


# Lueurs, du sombre au vif : l'or pur vire au kaki sur le bleu nuit, on le tire vers l'orange.
DAWN = [GOLD[0], GOLD[1], lerp_color(GOLD[2], ORANGE[2], 0.5)]
EMBER = [RUST[0], ORANGE[0], ORANGE[1]]


# ---------------------------------------------------------------- Outils communs

def _layer(w, h):
    """Calque transparent."""
    return Image.new("RGBA", (w, h), (0, 0, 0, 0))


def _alpha(col, a):
    """Couleur avec une autre opacité."""
    return (col[0], col[1], col[2], a)


def _shadow(img, cx, cy, rx, ry):
    """Ombre portée en deux paliers : pénombre puis cœur."""
    fill_ellipse(img, cx, cy, rx, ry, _alpha(SHADOW, 60))
    fill_ellipse(img, cx, cy, rx * 0.82, ry * 0.7, SHADOW)


def _halo(img, cx, cy, rx, ry, r, peak=110):
    """Flaque de lumière en trois paliers nets (du sombre au vif de la rampe), sous ce qui est déjà dessiné."""
    halo = _layer(*img.size)
    for y in range(img.height):
        for x in range(img.width):
            d = math.hypot((x + 0.5 - cx) / rx, (y + 0.5 - cy) / ry)
            if d < 1.0:
                step = min(2, int((1.0 - d) * 3))
                halo.putpixel((x, y), _alpha(r[step], peak * (3 + step) // 5))
    halo.alpha_composite(img)
    img.paste(halo)


def _aura(img, r, alphas=(130, 95, 75)):
    """Lueur de néon : anneaux d'un pixel autour du dessin, du vif au sombre de la rampe."""
    glow = _layer(*img.size)
    lit = np.asarray(img.getchannel("A")) > 120
    for i, a in enumerate(alphas):
        grown = _grow(lit, i % 2)
        glow.paste(_alpha(r[2 - i], a), (0, 0), Image.fromarray(grown & ~lit))
        lit = grown
    glow.alpha_composite(img)
    img.paste(glow)


def _grow(mask, diagonal=False):
    """Masque dilaté d'un pixel (4 voisins, ou 8 avec les diagonales)."""
    p = np.pad(mask, 1)
    out = p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    if diagonal:
        out = out | p[:-2, :-2] | p[2:, 2:] | p[:-2, 2:] | p[2:, :-2]
    return out


def _depth(img):
    """Distance au bord (1 = pixel de bord, 0 = vide) de la forme dessinée."""
    solid = np.asarray(img.getchannel("A")) > 120
    depth = np.zeros(solid.shape, int)
    while solid.any():
        depth += solid
        solid = ~_grow(~solid)
    return depth


def _spill(img, gx, gy, radius, col, k):
    """Reflet d'une source sur la matière proche, en trois paliers nets."""
    for y in range(max(0, int(gy - radius)), min(img.height, int(gy + radius + 1))):
        for x in range(max(0, int(gx - radius)), min(img.width, int(gx + radius + 1))):
            c = img.getpixel((x, y))
            d = math.hypot(x + 0.5 - gx, y + 0.5 - gy) / radius
            if c[3] == 255 and c != INK and d < 1.0:
                img.putpixel((x, y), lerp_color(c, col, k * math.ceil((1.0 - d) * 3) / 3))


def _columns(img, x, y, h, tones, r):
    """Volume vertical (tube, pilier) : un chiffre de la rampe r par colonne."""
    for i, t in enumerate(tones):
        fill_rect(img, x + i, y, 1, h, r[int(t)])


def _rows(img, x, y, w, tones, r):
    """Volume horizontal (poutre, rebord) : un chiffre de la rampe r par ligne."""
    for i, t in enumerate(tones):
        fill_rect(img, x, y + i, w, 1, r[int(t)])


def _grid(img, x, y, rows, palette):
    """Pose un motif dessiné en caractères."""
    img.alpha_composite(paint_grid(rows, palette, len(rows[0]), len(rows)), (x, y))


def _path(img, pts, col, thickness=1):
    """Ligne brisée passant par des points, entiers ou non."""
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        draw_line_px(img, round(xa), round(ya), round(xb), round(yb), col, thickness)


def _rim(img, col, k=0.6, dx=1):
    """Liseré néon : teinte les arêtes dont le voisin côté dx est vide (contre-jour)."""
    src = img.copy().load()
    for y in range(img.height):
        for x in range(img.width):
            nx = x + dx
            if src[x, y][3] == 255 and (not 0 <= nx < img.width or src[nx, y][3] == 0):
                img.putpixel((x, y), lerp_color(src[x, y], col, k))


def _finish(img, obj):
    """Pose l'objet cerné d'encre sur l'image (ombre et lueurs déjà en place)."""
    img.alpha_composite(add_outline(obj, INK))
    return img


def _sparkle(img, x, y, col, big):
    """Éclat en croix : cœur blanc, branches colorées."""
    star = _layer(*img.size)
    for r in range(1, 3 if big else 2):
        for ox, oy in ((-r, 0), (r, 0), (0, -r), (0, r)):
            if 0 <= x + ox < img.width and 0 <= y + oy < img.height:
                star.putpixel((x + ox, y + oy), _alpha(col, 230 if r == 1 else 120))
    star.putpixel((x, y), WHITE)
    img.alpha_composite(star)


# ---------------------------------------------------------------- Fissure de Rémanence (6 x 48x64)

# Contours brisés de la déchirure, de haut en bas : (x, y).
TEAR_L = [(27, 4), (21, 11), (23, 13), (15, 21), (18, 24), (12, 32), (15, 35), (13, 40), (19, 46), (18, 49), (22, 57)]
TEAR_R = [(22, 57), (28, 48), (26, 45), (34, 39), (31, 35), (36, 28), (31, 24), (34, 18), (28, 13), (30, 10), (27, 4)]
STARS = [(24, 9), (25, 14), (21, 17), (29, 17), (18, 27), (31, 22), (17, 33), (31, 33), (19, 38), (29, 39), (24, 43),
         (21, 41), (25, 48)]
CRACKS = [((17, 18), (11, 14), (8, 15), (5, 10)), ((11, 14), (10, 8)), ((13, 38), (8, 41), (5, 47)),
          ((33, 17), (38, 12), (40, 13), (42, 7)), ((35, 30), (39, 28), (42, 31)), ((29, 46), (35, 49), (36, 54))]
# L'âme s'efface vers le bas : a = lumière … f = presque nuit.
SOUL = ["....aab....", "...aabbc...", "...aabbc...", "...abbcc...", "....bbc....", ".....bc....", "...abbbcc.a",
        "..abbbbccbb", "..abbbbcbc.", "..b.bbc....", "..b.bbc....", "..d.bdc....", "..d.ddc....", "....dde....",
        "...ddeee...", "...dd.ee...", "...de.ee...", "...e...f...", "...f...f..."]
SOUL_TONES = {"a": WHITE, "b": CYAN[4], "c": CYAN[3], "d": VIOLET[3], "e": VIOLET[2], "f": VIOLET[1]}
SHARD_BIG = ["..h..", ".hm..", ".hml.", "hmml.", ".mld.", ".ld..", "..d.."]
SHARD_SMALL = [".h.", "hml", ".ld", ".d."]
GOLD_SHARD = {"h": GOLD[4], "m": GOLD[3], "l": GOLD[2], "d": GOLD[1]}
GLASS_SHARD = {"h": WHITE, "m": CYAN[3], "l": VIOLET[3], "d": VIOLET[2]}
# x, y, grande ?, palette, phase
SHARDS = [(3, 23, True, GOLD_SHARD, 0.0), (40, 17, True, GLASS_SHARD, 2.1), (39, 40, True, GOLD_SHARD, 4.2),
          (5, 34, False, GLASS_SHARD, 1.0), (15, 5, False, GOLD_SHARD, 3.1), (12, 51, False, GOLD_SHARD, 5.2)]


def _rift(frame, pulse):
    """Cœur de nuit étoilée cerné de blanc, une âme translucide la main contre la vitre."""
    s = _layer(48, 64)
    flick = [(x + (hash2d(i, frame // 2, 3) % 3 - 1) * (i % 2), y) for i, (x, y) in enumerate(TEAR_L + TEAR_R)]
    poly(s, flick, WHITE)
    depth = _depth(s)
    for y in range(64):
        for x in range(48):
            d = depth[y, x]
            if d == 0:
                continue
            side = CYAN if x < 24 else MAGENTA
            col = (WHITE, side[4] if pulse else side[3], VIOLET[2], VIOLET[1], VIOLET[0])[min(d, 5) - 1]
            if d > 5:
                col = NIGHT[0]
            s.putpixel((x, y), col)
    for i, (x, y) in enumerate(STARS):
        put_px(s, x, y, (VIOLET[3], WHITE, VIOLET[2])[(i + frame // 2) % 3])
    _grid(s, 18, 20 + (0, 0, 1, 1, 1, 0)[frame], SOUL, SOUL_TONES)
    return s


def _tinted(mask, col):
    """Copie unie du masque : une composante décalée de l'aberration chromatique."""
    out = _layer(*mask.size)
    out.paste(col, (0, 0), mask.getchannel("A").point(lambda a: 255 if a > 120 else 0))
    return out


def _fringed(shape, dx):
    """Franges cyan à gauche et magenta à droite, comme des canaux mal superposés."""
    out = _layer(*shape.size)
    out.alpha_composite(_tinted(shape, CYAN[2]).crop((dx, 0, shape.width, shape.height)))
    out.alpha_composite(_tinted(shape, MAGENTA[2]), (dx, 0))
    out.alpha_composite(shape)
    return out


def _fissure(frame):
    """Déchirure dans la réalité : lézardes, âme prisonnière, éclats en orbite, poussière d'or."""
    pulse = (0, 0, 1, 1, 1, 0)[frame]
    cracks = _layer(48, 64)
    for i, pts in enumerate(CRACKS):
        _path(cracks, pts if (i + frame) % 4 else pts[:-1], WHITE)
    img = _fringed(cracks, 1)
    img.alpha_composite(_fringed(_rift(frame, pulse), 1 + pulse))
    if frame in (2, 5):  # décrochage : quelques lignes glissent, comme une bande vidéo
        _slip(img, ((17, 2, 3), (39, 3, -3)) if frame == 2 else ((28, 2, -3), (46, 2, 4)))
    _aura(img, VIOLET, (130, 95, 75) if pulse else (105, 80))
    _halo(img, 23, 60, 18 + pulse, 3.6, VIOLET[1:], 170)
    for x, y, big, palette, phase in SHARDS:
        a = phase + frame * math.tau / 6
        _grid(img, x + round(math.cos(a)), y + round(math.sin(a) * 1.6), SHARD_BIG if big else SHARD_SMALL, palette)
    for i in range(7):
        x, y = 8 + hash2d(i, 1, 7) % 32, 54 - (i * 7 + frame * 9) % 54
        img.putpixel((x, y), GOLD[4] if (i + frame) % 3 else GOLD[2])
    return img


# ---------------------------------------------------------------- Écho : orbe de souvenir (4 x 32x32)

MEMORY = ["....oo...o", "....oo..oo", ".....o.oo.", "...ooooo..", "..o.oo....", ".o..oo....", ".o.oooo...",
          "...oooo...", "..oooooo..", "...o..o...", "...o..o..."]


def _echo(frame):
    """Bulle de souvenir qui flotte : une silhouette à tresse fait signe, des étincelles d'or autour."""
    img = _layer(32, 32)
    cy = 14 - (0, 1, 2, 1)[frame]
    s = _layer(32, 32)
    fill_ellipse(s, 16, cy, 9, 9, MAGENTA[2])
    fill_ellipse(s, 15, cy, 8.9, 8.9, CYAN[2])
    fill_ellipse(s, 15.5, cy, 8.4, 8.8, WHITE)
    fill_ellipse(s, 15.5, cy, 7.4, 7.8, VIOLET[2])
    fill_ellipse(s, 15.5, cy - 0.6, 7.2, 7.2, VIOLET[1])
    fill_ellipse(s, 15.5, cy - 1.4, 6.4, 6.4, VIOLET[0])
    fill_rect(s, 11, cy + 5, 9, 1, GOLD[2])
    _grid(s, 10, cy - 6, MEMORY, {"o": GOLD[4]})
    img.alpha_composite(s)
    for x, y in ((10, -4), (11, -5), (10, -3), (12, -6)):
        put_px(img, x, cy + y, WHITE)
    _aura(img, CYAN, (130, 95, 75) if frame % 2 else (105, 80))
    _halo(img, 16, 29, 8 + cy % 3, 2.4, CYAN, 150)
    for i in range(3):
        a = i * math.tau / 3 + frame * math.tau / 12
        _sparkle(img, round(16 + math.cos(a) * 12), round(cy + math.sin(a) * 9), GOLD[3], i == frame % 3)
    return img


# ---------------------------------------------------------------- Borne d'aube piratée (4 x 32x64)

HEART = ["oo.oo", "ooooo", ".ooo.", "..o.."]


def _dawn_globe(s, cx, cy, level):
    """L'aube captive : ciel, soleil qui se lève sur la mer, dans une boule de verre."""
    sky = [(NIGHT[0], NIGHT[1], VIOLET[0], VIOLET[1], MAGENTA[1]),
           (NIGHT[1], VIOLET[1], MAGENTA[1], CORAL[1], ORANGE[2]),
           (VIOLET[1], MAGENTA[1], CORAL[1], ORANGE[2], GOLD[3])][level]
    fill_ellipse(s, cx, cy, 8.5, 8.5, STEEL[4])
    inside = _layer(*s.size)
    fill_ellipse(inside, cx, cy, 7.5, 7.5, WHITE)
    horizon = int(cy) + 3
    sun = _layer(*s.size)
    fill_ellipse(sun, cx, horizon + 2 - level * 1.7, 3.6, 3.6, GOLD[4] if level else GOLD[2])
    for y in range(int(cy) - 8, int(cy) + 9):
        for x in range(int(cx) - 9, int(cx) + 10):
            if inside.getpixel((x, y))[3] == 0:
                continue
            if y >= horizon:
                glint = abs(x + 0.5 - cx) < 3.5 - (y - horizon) and (y - horizon) % 2 == 0
                col = GOLD[2 + level // 2] if glint and level else NIGHT[1]
            elif sun.getpixel((x, y))[3]:
                col = sun.getpixel((x, y))
            else:
                col = sky[min(4, (y - int(cy) + 7) // 2)]
            s.putpixel((x, y), col)
    _path(s, [(cx - 5, cy - 2), (cx - 5, cy - 4), (cx - 3, cy - 6)], WHITE)


def _borne_mast(s, level):
    """Socle, mât éventré, écran et batterie de récupération."""
    # socle à trois marches, filet d'or
    _columns(s, 9, 50, 3, "55444433332222", STEEL)
    _columns(s, 7, 53, 3, "554444433333322222", STEEL)
    _columns(s, 6, 56, 4, "44333333322222221111", STEEL)
    for x, y, w in ((9, 50, 14), (7, 53, 18)):
        fill_rect(s, x, y, w, 1, STEEL[5])
    fill_rect(s, 6, 56, 20, 1, GOLD[2])
    # mât émaillé HELIA, réparé au ruban
    _columns(s, 11, 27, 23, "4554443321", STEEL)
    _columns(s, 10, 30, 3, "444333222211", CONCRETE)
    fill_rect(s, 10, 31, 12, 1, CONCRETE[1])
    # trappe forcée : circuits à nu
    fill_rect(s, 13, 36, 6, 11, INK)
    fill_rect(s, 14, 37, 4, 9, NIGHT[1])
    for x, y, r in ((14, 38, GREEN), (16, 39, CYAN), (15, 41, MAGENTA), (17, 42, GREEN), (14, 44, CYAN)):
        put_px(s, x, y, r[2])
    # écran récupéré, à gauche ; batterie sanglée, à droite
    fill_rect(s, 3, 33, 9, 8, STEEL[1])
    _rows(s, 3, 33, 9, "3", STEEL)
    fill_rect(s, 4, 34, 7, 6, CYAN[0])
    _grid(s, 5, 35, HEART, {"o": CYAN[2 + level]})
    _columns(s, 20, 35, 12, "3322211", STEEL)
    for i in range(3):
        fill_rect(s, 21, 43 - i * 3, 4, 2, GREEN[2] if i <= level else NIGHT[1])


def _borne_crown(s, level):
    """Berceau doré et couronne de rayons : l'un manque, une antenne le remplace."""
    poly(s, [(6, 20), (25, 20), (21, 27), (10, 27)], GOLD[1])
    poly(s, [(6, 20), (12, 20), (14, 27), (10, 27)], GOLD[2])
    _path(s, [(6, 21), (10, 27)], GOLD[3])
    for pts in ([(15, 1), (15, 4)], [(5, 4), (7, 6)], [(2, 14), (5, 14)], [(26, 14), (29, 14)]):
        _path(s, pts, GOLD[2 + (level > 0)])
        _path(s, [(x + (pts[0][0] == pts[1][0]), y + (pts[0][0] != pts[1][0])) for x, y in pts], GOLD[1 + (level > 0)])
    _path(s, [(23, 8), (26, 5), (26, 1)], STEEL[3])
    put_px(s, 26, 1, RED[2])


def _borne(frame):
    """Borne HELIA piratée : l'aube captive monte et descend dans son globe."""
    level = (0, 1, 2, 1)[frame]
    s = _layer(32, 64)
    _borne_mast(s, level)
    _borne_crown(s, level)
    _spill(s, 16, 18, 20, GOLD[3], 0.24 * level)
    _dawn_globe(s, 16, 14, level)
    # câbles
    _path(s, [(17, 43), (21, 48), (27, 50), (28, 56), (24, 59)], MAGENTA[2])
    _path(s, [(7, 41), (8, 46), (12, 47)], CYAN[2])
    _path(s, [(10, 48), (4, 51), (3, 56), (6, 59), (13, 59)], ORANGE[2])
    img = _layer(32, 64)
    _shadow(img, 16, 61, 13, 2.4)
    _finish(img, s.crop((0, -2, 32, 62)))  # 2 px de marge en haut pour la lueur
    if level:
        lamp = img.crop((0, 0, 32, 30))
        _aura(lamp, DAWN, (130, 95, 75) if level > 1 else (90, 60))
        img.paste(lamp, (0, 0))
    _halo(img, 16, 60, 16, 4, DAWN, (60, 120, 200)[level])
    for i in range(2 * level):
        x, y = 3 + hash2d(i, 2, 11) % 26, 30 - (i * 8 + frame * 6) % 29
        if img.getpixel((x, y))[3] < 200:
            img.putpixel((x, y), GOLD[4])
    return img


# ---------------------------------------------------------------- Caisse-coffre connectée (2 x 32x32)

LOOT = [".ss.............", ".ss.........ww..", "slmd........vv..", "slmd..gggg..vv..", "slmd.ghhggg.vwv.",
        "slmd.ghkkgg.vvv.", "slmd.ggkkgg.vvv.", ".ss..gggggg.vvv.", ".ss...gggg..vvv.", ".ss...gggg..vvv."]
LOOT_TONES = {"s": STEEL[4], "d": STEEL[2], "m": MAGENTA[2], "l": MAGENTA[3], "g": GOLD[2], "h": GOLD[4], "k": NIGHT[1],
              "v": GREEN[2], "w": WHITE}


def _caisse_inside(img, s):
    """Couvercle rabattu derrière la cuve, butin dans sa mousse éclairée."""
    lid = _layer(32, 32)
    poly(lid, [(7, 3), (24, 3), (27, 11), (4, 11)], STEEL[2])
    _path(lid, [(4, 11), (7, 3), (24, 3)], STEEL[4])
    poly(lid, [(9, 5), (22, 5), (24, 11), (7, 11)], NIGHT[1])
    for y, tone in ((8, 0), (9, 0), (10, 1), (11, 1)):  # la lumière lèche la mousse du couvercle
        fill_rect(lid, 8, y, 16, 1, CYAN[tone])
    _finish(img, lid)
    fill_rect(s, 4, 13, 24, 7, STEEL[3])
    _rows(s, 6, 13, 20, "012334", CYAN)
    _grid(s, 8, 9, LOOT, LOOT_TONES)
    _rows(s, 4, 19, 24, "5", STEEL)


def _caisse_lid(s):
    """Couvercle fermé vu de dessus, fil de lumière rouge au joint."""
    poly(s, [(6, 9), (25, 9), (27, 14), (4, 14)], STEEL[3])
    _path(s, [(6, 9), (25, 9)], STEEL[5])
    poly(s, [(10, 11), (21, 11), (22, 13), (9, 13)], STEEL[2])
    _rows(s, 4, 15, 24, "4322", STEEL)
    fill_rect(s, 4, 19, 24, 1, RED[2])
    fill_rect(s, 4, 20, 24, 1, RED[0])
    for x, tones in ((4, "3222"), (24, "2211")):
        _columns(s, x, 14, 4, tones, ORANGE)
        _rows(s, x, 14, 4, "3", ORANGE)


def _caisse(opened):
    """Caisse connectée : verrou rouge fermée ; ouverte, le butin baigne dans le cyan."""
    img = _layer(32, 32)
    _shadow(img, 16, 29, 14, 2.6)
    s = _layer(32, 32)
    led = CYAN if opened else RED
    # cuve nervurée
    _rows(s, 4, 19, 24, "3222221111", STEEL)
    for x in (9, 21):
        fill_rect(s, x, 20, 1, 9, STEEL[1])
        fill_rect(s, x + 1, 20, 1, 8, STEEL[3])
    if opened:
        _caisse_inside(img, s)
    else:
        _caisse_lid(s)
    for x, tones in ((4, "3222"), (24, "2211")):  # coins renforcés
        _columns(s, x, 25, 4, tones, ORANGE)
    # verrou
    y = 21 if opened else 17
    fill_rect(s, 12, y, 8, 7, INK)
    fill_rect(s, 13, y + 1, 6, 5, NIGHT[1])
    fill_rect(s, 13, y + 3, 6, 2, led[1] if opened else led[2])
    fill_rect(s, 14, y + 3, 3, 1, led[2] if opened else led[3])
    _finish(img, s)
    if opened:
        _aura(img, CYAN, (105, 80))
        _sparkle(img, 24, 6, CYAN[3], True)
        _sparkle(img, 9, 7, CYAN[3], False)
    return img


# ---------------------------------------------------------------- Sorties : chevrons au sol (4 x 32x32)

def _sortie(turn):
    """Chevrons qui s'allument l'un après l'autre vers la sortie ; turn = rotation depuis « haut »."""
    def draw(frame):
        """Image frame : le chevron allumé avance, les autres restent en veille."""
        img = _layer(32, 32)
        for i, tip in enumerate((19, 10, 1)):
            lit = 2 if i == frame else int(i == frame - 1)
            for k in range(-9, 10):
                x = 16 + k - (k > 0)
                for j in range(4):
                    img.putpixel((x, tip + abs(k) - (k != 0) + j), (CYAN[1], CYAN[2], CYAN[3])[lit] if j in (0, 3) else
                                 (CYAN[2], CYAN[3], WHITE)[lit])
        _aura(img, [INK] * 3, (150,))
        return img if turn is None else img.transpose(turn)
    return draw


# ---------------------------------------------------------------- Grille laser (2 x 64x48)

def _grille(opened):
    """Deux poteaux et cinq faisceaux ; ouverte, il ne reste qu'un fil de lumière au sol."""
    img = _layer(64, 48)
    led = CYAN if opened else RED
    s = _layer(64, 48)
    for x in (3, 51):
        _shadow(img, x + 5, 45, 8, 2.4)
        _columns(s, x + 1, 5, 34, "34432211", STEEL)
        fill_rect(s, x + 3, 8, 4, 29, NIGHT[0])
        for y in range(10, 36, 6):  # émetteurs
            fill_rect(s, x + 3, y, 4, 3, led[0] if opened else led[1])
            fill_rect(s, x + 4, y + 1, 2, 1, led[1] if opened else led[3])
        _rows(s, x, 1, 10, "54332", STEEL)
        fill_rect(s, x + 2, 3, 6, 2, led[2])
        fill_rect(s, x + 3, 3, 3, 1, led[3])
        for y in range(39, 46):  # pied rayé jaune et encre
            for i in range(10):
                put_px(s, x + i, y, (GOLD[3] if i < 5 else GOLD[2]) if (i + y) % 6 < 3 else NIGHT[0])
        fill_rect(s, x, 38, 10, 1, STEEL[4])
    if opened:
        fill_rect(img, 14, 44, 36, 1, CYAN[1])  # seuil éteint, passage libre
        for x in range(16, 49, 8):
            fill_rect(img, x, 44, 4, 1, CYAN[3])
        return _finish(img, s)
    beams = _layer(64, 48)
    for y in range(11, 36, 6):
        fill_rect(beams, 10, y - 1, 44, 3, RED[2])
        fill_rect(beams, 10, y, 44, 1, WHITE)
    _aura(beams, RED, (120,))
    img.alpha_composite(beams)
    _halo(img, 32, 45, 22, 3, RED, 160)
    return _finish(img, s)


# ---------------------------------------------------------------- Lampadaire HELIA (2 x 32x80)

def _lampadaire(lit):
    """Lampadaire HELIA coiffé du demi-soleil de la marque."""
    s = _layer(32, 80)
    _columns(s, 14, 24, 46, "5432", STEEL)
    for y in (28, 63):
        _rows(s, 13, y, 6, "321", GOLD)
    # pied : trois marches émaillées, filet d'or
    _rows(s, 12, 66, 8, "5433", STEEL)
    _rows(s, 10, 70, 12, "5443", STEEL)
    _rows(s, 9, 74, 14, "322", STEEL)
    fill_rect(s, 9, 74, 14, 1, GOLD[2])
    # haut-parleur d'AUBE et lecteur d'abonnement : vert si c'est payé, rouge sinon
    fill_rect(s, 11, 35, 10, 9, STEEL[4])
    _rows(s, 11, 35, 10, "5", STEEL)
    fill_rect(s, 20, 36, 1, 8, STEEL[2])
    fill_ellipse(s, 16, 39.5, 3.4, 3.4, GOLD[2])
    fill_ellipse(s, 16, 39.5, 2.4, 2.4, NIGHT[1])
    put_px(s, 15, 38, GOLD[4] if lit else NIGHT[3])
    fill_rect(s, 13, 48, 6, 8, NIGHT[1])
    fill_rect(s, 14, 49, 4, 3, GREEN[2] if lit else RED[2])
    fill_rect(s, 14, 53, 4, 1, STEEL[2])
    # tête : le demi-soleil de la marque au-dessus de sa barre de lumière
    dull = [NIGHT[1], GOLD[0], GOLD[0], GOLD[0], GOLD[1]]
    _helia(s, 16, 20, 7, GOLD if lit else dull, 0 if lit else 3)
    _rows(s, 3, 20, 26, "43" if lit else "21", GOLD)
    fill_rect(s, 4, 22, 24, 2, WHITE if lit else NIGHT[2])
    _rows(s, 12, 24, 8, "32", STEEL)
    img = _layer(32, 80)
    if not lit:
        _shadow(img, 16, 76, 10, 2.6)
        return _finish(img, s)
    _spill(s, 16, 22, 30, GOLD[3], 0.6)
    poly(img, [(5, 24), (26, 24), (30, 76), (1, 76)], _alpha(GOLD[2], 44))
    poly(img, [(9, 24), (22, 24), (25, 76), (6, 76)], _alpha(GOLD[2], 78))
    _halo(img, 16, 75, 15, 4.5, DAWN, 190)
    _finish(img, s)
    head = img.crop((0, 0, 32, 24))
    _helia(head, 16, 20, 7, GOLD[:2] + [GOLD[3]] + GOLD[3:])
    _aura(head, DAWN)
    img.paste(head, (0, 0))
    return img


def _helia(s, cx, y, r, tones, rays=3):
    """Logo HELIA : demi-soleil de rayon r posé sur la ligne y, couronné de rayons."""
    for i in range(7 if rays else 0):
        a = math.pi * i / 6
        for d in range(r + 2, r + 2 + rays + (i % 2 == 1)):
            put_px(s, math.floor(cx + math.cos(a) * d), math.floor(y - 0.5 - math.sin(a) * d), tones[2])
    for dy in range(1, r + 1):
        half = round(math.sqrt(r * r - (dy - 0.5) ** 2))
        for x in range(cx - half, cx + half):
            put_px(s, x, y - dy, tones[4] if x < cx and dy > r // 3 else tones[3])


# ---------------------------------------------------------------- Brasero : fût en feu (4 x 32x48)

def _flame(img, cx, base, height, width, phase, cols):
    """Langue de feu : profil en goutte qui ondule, couleurs de l'extérieur vers le cœur."""
    for i, col in enumerate(cols):
        k = 1.0 - i * 0.24
        h = height * k
        for dy in range(int(h) + 1):
            t = dy / max(1.0, h)
            half = width * k * ((0.75 + t) if t < 0.25 else (1.0 - t) / 0.75)
            mid = cx + math.sin(phase + t * 4.0) * 1.8 * t
            for x in range(math.floor(mid - half), math.ceil(mid + half) + 1):
                if abs(x + 0.5 - mid) <= half + 0.2:
                    put_px(img, x, base - dy, col)


def _brasero(frame):
    """Feu dans un fût percé : le brasier du quai."""
    img = _layer(32, 48)
    ph = frame * math.pi / 2
    _halo(img, 16, 44, 15, 3.6, EMBER, 140 + 40 * (frame % 2))
    _shadow(img, 16, 44, 10, 2.4)
    back = _layer(32, 48)
    fill_ellipse(back, 16, 24, 9, 3, RUST[1])
    fill_ellipse(back, 16, 24.5, 7.5, 2, RED[0])
    _finish(img, back)
    fire = _layer(32, 48)
    cols = (RED[2], ORANGE[2], GOLD[3], GOLD[4])
    _flame(fire, 11, 25, 9 + 2 * (frame % 2), 3.4, ph + 1.0, cols[:3])
    _flame(fire, 21, 25, 12 - 2 * (frame % 2), 3.6, ph + 2.2, cols[:3])
    _flame(fire, 16, 25, 19 + (0, 2, 1, -1)[frame], 5.2, ph, cols)
    _aura(fire, [RED[1]] * 3, (255,))
    _aura(fire, EMBER)
    img.alpha_composite(fire)
    s = _layer(32, 48)
    _columns(s, 7, 25, 19, "233322221111110001", RUST)
    for x in range(7, 25):  # bord avant du fût : l'ellipse de l'ouverture
        dip = round(2.4 * math.sqrt(max(0.0, 1 - ((x - 15.5) / 9) ** 2)))
        for y in range(25, 25 + dip):
            s.putpixel((x, y), (0, 0, 0, 0))
        put_px(s, x, 25 + dip, ORANGE[3] if x < 18 else ORANGE[2])
    for y in (32, 38):
        _columns(s, 7, y, 1, "333333222222111111", RUST)
        _columns(s, 7, y + 1, 1, "000000000000000000", RUST)
    for i, (x, y) in enumerate(((9, 34), (15, 34), (21, 34), (12, 40), (18, 40))):  # trous percés en quinconce
        fill_rect(s, x, y, 2, 3, GOLD[3] if (i + frame) % 4 else ORANGE[2])
        fill_rect(s, x, y + 2, 2, 1, ORANGE[1])
    _finish(img, s)
    for i in range(5):
        x, y = 9 + hash2d(i, 7, 23) % 14, 14 - (frame * 4 + i * 5) % 16
        if 0 <= y:
            img.putpixel((x + (frame + i) % 2, y), GOLD[3] if (i + frame) % 2 else ORANGE[2])
    return img


# ---------------------------------------------------------------- Borne d'information (2 x 32x48)

# Page qui défile : (retrait, longueur, teinte) par ligne de texte.
PAGE = [(0, 8, 4), (0, 11, 2), (0, 9, 2), (0, 0, 0), (0, 6, 4), (0, 10, 2)]


def _terminal(frame):
    """Borne d'information : plan du quartier et texte qui défile."""
    img = _layer(32, 48)
    _halo(img, 16, 44, 15, 3.4, CYAN, 150)
    _shadow(img, 16, 44, 10, 2.2)
    s = _layer(32, 48)
    _rows(s, 8, 40, 16, "43221", STEEL)
    _columns(s, 7, 11, 30, "543333332222222211", STEEL)
    _rows(s, 7, 11, 18, "5", STEEL)
    fill_rect(s, 8, 13, 16, 26, INK)
    fill_rect(s, 9, 14, 14, 24, CYAN[0])
    # plan du quartier : rues, itinéraire, point qui clignote
    for pts in ([(9, 18), (22, 18)], [(13, 14), (13, 22)], [(19, 14), (19, 22)]):
        _path(s, pts, CYAN[1])
    _path(s, [(10, 21), (13, 21), (13, 18), (19, 18), (19, 15)], CYAN[3])
    fill_rect(s, 18, 14, 3, 3, MAGENTA[3 - frame])
    fill_rect(s, 9, 23, 14, 1, CYAN[2])
    for i in range(6):
        indent, length, tone = PAGE[(i + frame * 2) % len(PAGE)]
        if tone:
            fill_rect(s, 10 + indent, 25 + i * 2, length, 1, CYAN[tone])
    # pastille « i » : le point d'information se reconnaît de loin
    fill_ellipse(s, 16, 9, 6, 6, CYAN[1])
    fill_ellipse(s, 15.6, 8.6, 5.2, 5.2, CYAN[2])
    _grid(s, 14, 5, [".oo.", "....", "ooo.", ".oo.", ".oo.", ".oo.", "oooo"], {"o": WHITE})
    _finish(img, s)
    _aura(img, CYAN, (105, 80))
    return img


# ---------------------------------------------------------------- Enseignes néon (4 x 64x48)

# Lettres en tracés sur une grille de 4 x 6 unités : « xy xy … | … ».
STROKES = {
    "A": "06 02 20 42 46|04 44", "B": "03 33 42 41 30 00 06 36 45 44 33", "D": "00 30 41 45 36 06 00",
    "E": "40 00 06 46|03 33", "G": "41 30 10 01 05 16 36 45 43 23", "H": "00 06|40 46|03 43", "I": "00 06",
    "L": "00 06 46", "M": "06 00 23 40 46", "N": "06 00 46 40", "O": "10 30 41 45 36 16 05 01 10",
    "P": "06 00 30 41 42 33 03", "R": "06 00 30 41 42 33 03|23 46", "S": "41 30 10 01 02 13 33 44 45 36 16 05",
    "U": "00 05 16 36 45 40", "0": "10 30 41 45 36 16 05 01 10", "1": "01 10 16|06 26", "2": "01 10 30 41 42 06 46",
    "4": "36 30 04 44", "6": "41 30 10 01 05 16 36 45 44 33 03", "7": "00 40 16", "+": "21 25|03 43", "/": "06 30",
}


def _letters(text, x, y, ux, uy, gap):
    """Tracés en pixels d'un texte : ux et uy = taille d'une unité, gap = écart entre lettres."""
    out = []
    for ch in text:
        strokes = [[(int(p[0]), int(p[1])) for p in part.split()] for part in STROKES[ch].split("|")]
        out += [[(x + px * ux, y + py * uy) for px, py in pts] for pts in strokes]
        x += max(px for pts in strokes for px, _ in pts) * ux + gap
    return out


def _neon(img, paths, r, thickness=3, glow=None):
    """Tubes néon : gaine saturée, âme presque blanche, lueur qui bave sur le support."""
    tube = _layer(*img.size)
    for pts in paths:
        _path(tube, pts, r[2], thickness)
    for pts in paths:
        _path(tube, pts, r[-1])
    _aura(tube, glow or r)
    img.alpha_composite(tube)


CROSS = [(24, 6), (39, 6), (39, 16), (49, 16), (49, 31), (39, 31), (39, 41), (24, 41), (24, 31), (14, 31), (14, 16),
         (24, 16), (24, 6)]


def _enseigne(kind):
    """Enseigne néon : 0 BAR, 1 croix de pharmacie, 2 24/7, 3 AUBE+ (HELIA)."""
    img = _layer(64, 48)
    s = _layer(64, 48)
    if kind == 1:
        _rows(s, 50, 21, 12, "432", STEEL)  # potence scellée au mur
        _columns(s, 60, 16, 14, "431", STEEL)
        poly(s, [(x + (2 if x > 31 else -2), y + (2 if y > 23 else -2)) for x, y in CROSS], NIGHT[0])
    else:
        x, y, w, h = ((3, 4, 58, 40), None, (3, 8, 58, 32), (2, 2, 60, 44))[kind]
        fill_rect(s, x, y, w, h, STEEL[4] if kind == 3 else STEEL[1])
        fill_rect(s, x + 1, y + 1, w - 2, h - 2, NIGHT[1] if kind == 3 else NIGHT[0])
        for cx, cy in ((x + 2, y + 2), (x + w - 3, y + 2), (x + 2, y + h - 3), (x + w - 3, y + h - 3)):
            put_px(s, cx, cy, GOLD[2] if kind == 3 else STEEL[3])
    _finish(img, s)
    if kind == 0:
        _neon(img, [[(9, 8), (54, 8), (56, 10), (56, 37), (54, 39), (9, 39), (7, 37), (7, 10), (9, 8)]], CYAN)
        _neon(img, _letters("BAR", 12, 15, 2.5, 3, 5), MAGENTA)
    elif kind == 1:
        _neon(img, [CROSS], GREEN)
        plus = _layer(64, 48)
        fill_rect(plus, 29, 11, 6, 26, GREEN[2])
        fill_rect(plus, 19, 21, 26, 6, GREEN[2])
        fill_rect(plus, 31, 13, 2, 22, GREEN[3])
        fill_rect(plus, 21, 23, 22, 2, GREEN[3])
        img.alpha_composite(plus)
    elif kind == 2:
        _neon(img, _letters("24", 9, 14, 2, 3, 5), CYAN)
        _neon(img, _letters("/", 34, 14, 2, 3, 5), MAGENTA)
        _neon(img, _letters("7", 45, 14, 2, 3, 5), CYAN)
    else:
        gold = _layer(64, 48)
        _helia(gold, 32, 19, 9, GOLD)
        fill_rect(gold, 12, 20, 40, 1, GOLD[3])
        _bold(gold, _letters("AUBE+", 8, 26, 1.5, 2, 4), GOLD[4])
        _aura(gold, DAWN)
        img.alpha_composite(gold)
    return img


# ---------------------------------------------------------------- Distributeur de boissons (2 x 32x48)

CANS = [MAGENTA, CYAN, GREEN, ORANGE, VIOLET, GOLD]


def _distributeur(lit):
    """Distributeur de sodas : éteint et vitre étoilée, ou allumé."""
    img = _layer(32, 48)
    _shadow(img, 16, 45, 14, 2)
    s = _layer(32, 48)
    r = MAGENTA if lit else [NIGHT[1], NIGHT[2], NIGHT[3], NIGHT[4]]
    _rows(s, 3, 3, 26, "332", r)
    fill_rect(s, 3, 6, 26, 38, r[1])
    fill_rect(s, 3, 6, 1, 38, r[2])
    fill_rect(s, 27, 6, 2, 38, r[0])
    # bandeau de marque
    fill_rect(s, 3, 7, 26, 9, WHITE if lit else NIGHT[4])
    _text(s, 5, 8, "SODA", MAGENTA[1] if lit else NIGHT[1])
    # vitrine : trois rangées de canettes sous un tube blanc
    fill_rect(s, 4, 17, 19, 18, INK)
    fill_rect(s, 5, 18, 17, 16, CYAN[1] if lit else NIGHT[1])
    fill_rect(s, 5, 18, 17, 1, WHITE if lit else NIGHT[2])
    for row in range(3):
        y = 20 + row * 5
        for i in range(4):
            c = CANS[(i + row * 2) % len(CANS)]
            can = [c[1], c[2], c[3]] if lit else [lerp_color(c[1], NIGHT[1], k) for k in (0.8, 0.65, 0.5)]
            _columns(s, 6 + i * 4, y, 4, "210", can)
            fill_rect(s, 6 + i * 4, y, 3, 1, STEEL[5] if lit else NIGHT[3])
        fill_rect(s, 5, y + 4, 17, 1, NIGHT[0])
    if not lit:  # vitre étoilée
        for pts in ([(13, 26), (8, 19)], [(13, 26), (20, 20)], [(13, 26), (17, 33)], [(13, 26), (6, 30)]):
            _path(s, pts, NIGHT[4])
    # monnayeur, clavier, trappe
    fill_rect(s, 24, 18, 3, 4, NIGHT[0])
    fill_rect(s, 24, 19, 3, 2, GREEN[2] if lit else RED[1])
    for y in (24, 26, 28):
        fill_rect(s, 24, y, 3, 1, STEEL[4] if lit else NIGHT[3])
    fill_rect(s, 25, 31, 1, 3, INK)
    fill_rect(s, 6, 37, 16, 5, INK)
    fill_rect(s, 7, 40, 14, 1, r[2])
    fill_rect(s, 3, 43, 26, 1, INK)
    if lit:
        for x, y in ((11, 38), (12, 38), (13, 38), (11, 39), (12, 39), (13, 39)):  # une canette oubliée
            put_px(s, x, y, GOLD[3 if y == 38 else 2])
    _finish(img, s)
    if lit:
        _aura(img, MAGENTA, (105, 80))
    return img


# ---------------------------------------------------------------- Conteneurs (3 x 96x64)

BOX_RUST = RUST + [rgba("#f3b27c")]
BOX_BLUE = [NIGHT[1], lerp_color(NIGHT[2], CYAN[0], 0.6), lerp_color(NIGHT[3], CYAN[1], 0.55),
            lerp_color(NIGHT[4], CYAN[2], 0.45), lerp_color(STEEL[4], CYAN[3], 0.5)]
BOX_GREEN = [lerp_color(NIGHT[0], GREEN[0], 0.6), lerp_color(GREEN[0], NIGHT[2], 0.2),
             lerp_color(GREEN[1], NIGHT[3], 0.4), lerp_color(GREEN[2], NIGHT[4], 0.55),
             lerp_color(GREEN[3], STEEL[4], 0.5)]


def _bold(img, paths, col):
    """Lettres pleines : chaque tracé élargi à 2 px."""
    for pts in paths:
        for ox, oy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            _path(img, [(x + ox, y + oy) for x, y in pts], col)


def _text(img, x, y, text, col):
    """Texte 5 x 7 (une unité par pixel)."""
    for pts in _letters(text, x, y, 1, 1, 2):
        _path(img, pts, col)


def _conteneur(kind):
    """Conteneur maritime : 0 rouillé, 1 bleu tagué, 2 vert habité."""
    r = (BOX_RUST, BOX_BLUE, BOX_GREEN)[kind]
    img = _layer(96, 64)
    _shadow(img, 49, 59, 47, 4)
    s = _layer(96, 64)
    # dessus mouillé, nervures à peine marquées
    fill_rect(s, 2, 4, 92, 17, lerp_color(r[2], r[3], 0.45))
    for x in range(7, 91, 6):
        fill_rect(s, x, 6, 1, 13, r[2])
        fill_rect(s, x + 1, 6, 1, 13, r[3])
    _rows(s, 2, 4, 92, "4", r)
    # façade ondulée : arête éclairée, creux dans l'ombre, de plus en plus sombre vers le sol
    for y in range(21, 59):
        k = 0.0 if y < 34 else (0.1 if y < 46 else 0.2)
        for x in range(2, 94):
            put_px(s, x, y, lerp_color(r[int("322110"[(x - 6) % 6])], NIGHT[0], k))
    _rows(s, 2, 20, 92, "43210", r)
    _rows(s, 2, 54, 92, "02110", r)
    for x, tones in ((2, "3221"), (90, "2110")):
        _columns(s, x, 21, 38, tones, r)
    for x in (2, 89):
        for y in (20, 55):
            fill_rect(s, x, y, 5, 4, STEEL[2])
            _rows(s, x, y, 5, "4", STEEL)
            fill_rect(s, x + 2, y + 1, 2, 2, INK)
    for i in range(12):  # coulures sous le longeron
        x, n = 8 + hash2d(i, kind, 3) % 80, 3 + hash2d(i, kind, 4) % 9
        fill_rect(s, x, 25, 1, n, RUST[0])
        put_px(s, x, 25 + n, RUST[1])
    (_rust_marks, _rebel_tag, _squat_window)[kind](s)
    _rim(s, MAGENTA[2] if kind == 1 else CYAN[2], 0.55)
    _finish(img, s)
    top = _layer(96, 64)
    (_crow, _gull, _solar_panel)[kind](top)
    return _finish(img, top)


CROW = [".......kkk...", "......kkakk..", "......kkkkooo", "...kkkkkkkoo.", ".kkvvvvkkk...", "kkvvvvkkkk...",
        "kvvvvkkkk....", "k...kkk......", "....o.o......"]
GULL = ["..www......", ".wwkw......", "oowwww.....", "..wwwwwww..", "..wwggggggk", "..wwwggggk.", "...wwwww...",
        "....o.o...."]


def _crow(s):
    """Le corbeau de Nocturne veille sur 06 12."""
    _grid(s, 66, 5, CROW, {"k": NIGHT[1], "v": NIGHT[3], "a": GOLD[3], "o": STEEL[2]})


def _gull(s):
    """Goéland du port, perché sur le toit."""
    _grid(s, 66, 5, GULL, {"w": STEEL[5], "g": STEEL[3], "k": INK, "o": ORANGE[2]})


def _solar_panel(s):
    """Panneau solaire récupéré et antenne : sous le Voile, aucun des deux ne capte rien."""
    poly(s, [(52, 6), (74, 6), (77, 15), (49, 15)], STEEL[3])
    poly(s, [(53, 7), (73, 7), (76, 14), (50, 14)], NIGHT[2])
    for x0, x1 in ((58, 57), (63, 63), (68, 69)):
        _path(s, [(x0, 7), (x1, 14)], STEEL[1])
    _path(s, [(52, 10), (75, 10)], STEEL[1])
    _path(s, [(54, 8), (56, 8)], NIGHT[4])
    _path(s, [(84, 15), (84, 1)], STEEL[4])
    for y, half in ((2, 4), (5, 3), (8, 2)):
        fill_rect(s, 84 - half, y, 2 * half + 1, 1, STEEL[4])


def _rust_marks(s):
    """Tôle mangée par le sel : plaques de rouille et immatriculation au pochoir."""
    for cx, cy, rx, ry in ((66, 47, 13, 6), (75, 42, 7, 5), (24, 52, 9, 3)):
        for y in range(cy - ry, cy + ry + 1):
            for x in range(cx - rx, cx + rx + 1):
                d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 + (hash2d(x // 2, y // 2, 6) % 5) * 0.12
                if d < 1.0 and y < 54:
                    put_px(s, x, y, RUST[0] if d < 0.45 else RUST[1])
    _bold(s, _letters("0612", 12, 30, 2, 2, 4), STEEL[4])


def _rebel_tag(s):
    """Graffiti : le soleil de HELIA barré d'un trait rageur."""
    tag = _layer(96, 64)
    _helia(tag, 32, 45, 9, [GOLD[1], GOLD[1], CYAN[2], CYAN[2], CYAN[3]], 3)
    fill_rect(tag, 16, 46, 33, 2, CYAN[2])
    _path(tag, [(17, 52), (48, 29)], MAGENTA[2], 3)
    for x, y, n in ((22, 50, 4), (36, 39, 6), (44, 33, 5)):  # la peinture a coulé
        fill_rect(tag, x, y, 1, n, MAGENTA[2])
    s.alpha_composite(tag)
    _text(s, 64, 28, "PB07", STEEL[4])


CAT = ["o..o....", "oooo....", "oooo...o", "oooo...o", ".oooooo.", ".ooooo..", ".ooooo..", ".ooooo..", ".oooooo."]


def _squat_window(s):
    """Quelqu'un vit là : fenêtre découpée, lumière chaude, un chat, une guirlande."""
    fill_rect(s, 20, 29, 24, 17, INK)
    fill_rect(s, 21, 30, 22, 15, GOLD[3])
    fill_rect(s, 21, 30, 22, 3, GOLD[4])
    poly(s, [(21, 30), (27, 30), (24, 37), (21, 42)], CORAL[1])
    poly(s, [(42, 30), (36, 30), (39, 37), (42, 42)], CORAL[1])
    _grid(s, 28, 36, CAT, {"o": INK})
    fill_rect(s, 31, 30, 1, 5, INK)
    _rows(s, 18, 46, 28, "42", STEEL)
    for i in range(12):
        x = 14 + i * 6
        y = 26 + round(2.4 * math.sin(i * 1.05) ** 2)
        put_px(s, x, y, (GOLD[4], CYAN[3], MAGENTA[3])[i % 3])
        put_px(s, x, y + 1, (GOLD[2], CYAN[2], MAGENTA[2])[i % 3])
    for x in range(18, 46):  # la lumière tombe sur la tôle
        for y in range(48, 54):
            if abs(x - 31.5) < 11 + (y - 48) // 2:
                s.putpixel((x, y), lerp_color(s.getpixel((x, y)), GOLD[2], 0.4 if y < 51 else 0.25))
    # porte découpée au chalumeau, hublot éteint
    fill_rect(s, 62, 30, 15, 24, INK)
    _columns(s, 63, 31, 23, "3222222222221", BOX_GREEN)
    fill_rect(s, 66, 34, 7, 6, INK)
    fill_rect(s, 67, 35, 5, 4, NIGHT[2])
    _path(s, [(67, 37), (69, 35)], NIGHT[4])
    fill_rect(s, 73, 43, 2, 2, GOLD[3])


# ---------------------------------------------------------------- Camion autonome HELIA encastré (2 x 128x96)

def _shear(img, face, x, y, slope):
    """Plaque une face dessinée à plat sur un pan fuyant : chaque colonne glisse selon la pente."""
    for u in range(face.width):
        img.alpha_composite(face.crop((u, 0, u + 1, face.height)), (x + u, y + math.floor(u * slope)))


def _wheel(s, cx, cy, r):
    """Roue pleine : pneu, jante, moyeu."""
    fill_ellipse(s, cx, cy, r, r, NIGHT[0])
    fill_ellipse(s, cx - 0.5, cy - 0.5, r - 1, r - 1, NIGHT[1])
    fill_ellipse(s, cx, cy, r - 2.5, r - 2.5, STEEL[1])
    fill_ellipse(s, cx - 0.5, cy - 0.5, r - 3.5, r - 3.5, STEEL[3])
    fill_ellipse(s, cx, cy, 1.5, 1.5, NIGHT[1])


def _camion_flank(lit):
    """Flanc vu à plat : module moteur aveugle, caisse blanche au soleil doré, roues."""
    f = _layer(78, 52)
    _rows(f, 0, 0, 78, "5555555544444444444444444444444433333322", STEEL)
    fill_rect(f, 0, 37, 78, 1, GOLD[2])
    fill_rect(f, 0, 38, 78, 5, NIGHT[1])
    # jointure entre le module et la caisse
    fill_rect(f, 16, 0, 4, 40, NIGHT[0])
    for y in range(4, 34, 3):
        fill_rect(f, 17, y, 2, 1, STEEL[1])
    # module : bandeau de capteurs qui revient sur le flanc, grille d'aération
    fill_rect(f, 0, 7, 11, 8, NIGHT[0])
    _path(f, [(3, 13), (7, 8)], NIGHT[3])
    fill_rect(f, 0, 11, 9, 1, GOLD[3] if lit else RED[1])
    fill_rect(f, 3, 20, 9, 11, STEEL[3])
    for y in range(21, 31, 2):
        fill_rect(f, 4, y, 7, 1, STEEL[1])
    # caisse : panneaux rivetés, marque
    fill_rect(f, 20, 0, 1, 37, WHITE)
    for u in (21, 76):
        for y in range(3, 36, 4):
            put_px(f, u, y, STEEL[2])
    _helia(f, 48, 16, 8, [GOLD[1], GOLD[1], GOLD[2], GOLD[2], GOLD[3]], 2)
    fill_rect(f, 30, 17, 36, 1, GOLD[2])
    _bold(f, _letters("HELIA", 25, 21, 2, 2, 4), NIGHT[2])
    for u in (24, 37, 45):
        fill_rect(f, u, 39, 4, 2, ORANGE[2])
    fill_rect(f, 77, 0, 1, 37, CYAN[3])
    for u in (8, 55, 69):
        fill_rect(f, u - 7, 38, 16, 5, NIGHT[0])
        _wheel(f, u + 1, 45, 6.6)
    return f


def _camion_front(lit):
    """Face avant sans pare-brise : un masque blanc, deux phares, le coin gauche enfoncé."""
    f = _layer(30, 46)
    _rows(f, 0, 0, 30, "5544444444444444443333333333333333222222111111", STEEL)
    fill_rect(f, 0, 6, 30, 9, NIGHT[0])
    _path(f, [(12, 13), (18, 7)], NIGHT[2])
    _path(f, [(14, 13), (20, 7)], NIGHT[3])
    fill_rect(f, 2, 11, 28, 1, GOLD[3] if lit else RED[1])
    _helia(f, 17, 24, 4, GOLD, 1)
    fill_rect(f, 11, 25, 12, 1, GOLD[2])
    fill_rect(f, 0, 36, 30, 8, NIGHT[1])
    for y in (38, 41):
        fill_rect(f, 3, y, 24, 1, STEEL[1])
    # nez enroulé autour de la borne : la tôle plie en trois facettes
    poly(f, [(0, 16), (11, 16), (15, 22), (0, 27)], STEEL[4])
    poly(f, [(0, 25), (15, 22), (17, 32), (12, 46), (0, 46)], STEEL[1])
    poly(f, [(14, 22), (17, 31), (15, 46), (13, 46), (15, 32), (12, 23)], GOLD[4] if lit else STEEL[4])
    _path(f, [(11, 16), (16, 22), (18, 31), (16, 45)], INK)
    # phare survivant, bouclier éraflé d'orange : la peinture de la caisse du vélo
    fill_rect(f, 19, 27, 8, 7, NIGHT[0])
    fill_rect(f, 20, 28, 6, 5, GOLD[4] if lit else STEEL[2])
    fill_rect(f, 20, 28, 6, 2, WHITE if lit else STEEL[3])
    _path(f, [(18, 37), (26, 39)], ORANGE[2])
    _path(f, [(20, 40), (27, 41)], ORANGE[1])
    fill_rect(f, 28, 0, 2, 36, STEEL[5])
    return f


def _camion(lit):
    """Camion autonome HELIA encastré dans une borne ; allumé, un phare éclaire encore le sol."""
    img = _layer(128, 96)
    poly(img, [(8, 80), (44, 93), (127, 82), (122, 70), (30, 72)], _alpha(SHADOW, 100))
    if lit:  # le phare survivant éclaire le sol devant le nez
        beam = _layer(128, 96)
        poly(beam, [(30, 60), (36, 72), (42, 90), (2, 88)], _alpha(GOLD[2], 90))
        poly(beam, [(30, 62), (34, 72), (30, 90), (8, 88)], _alpha(GOLD[3], 120))
        img.alpha_composite(beam)
        _halo(img, 23, 89, 23, 6.5, DAWN, 230)
    s = _layer(128, 96)
    # toit : bord clair, panneaux solaires, balise au-dessus du module
    poly(s, [(40, 40), (117, 28), (88, 13), (11, 25)], STEEL[4])
    _path(s, [(11, 25), (88, 13), (117, 28)], WHITE)
    _path(s, [(12, 26), (40, 40), (117, 28)], STEEL[5])
    poly(s, [(60, 36), (108, 28), (87, 17), (39, 25)], NIGHT[1])
    for k in range(5):
        x0, y0 = 40 + k * 10, 25 - k * 1.7
        poly(s, [(x0, y0), (x0 + 7, y0 - 1.2), (x0 + 16, y0 + 3.6), (x0 + 9, y0 + 4.8)], NIGHT[3])
        poly(s, [(x0 + 10, y0 + 5.4), (x0 + 17, y0 + 4.2), (x0 + 26, y0 + 9), (x0 + 19, y0 + 10.2)], NIGHT[2])
        _path(s, [(x0 + 1, y0), (x0 + 6, y0 - 1)], NIGHT[4])
    _shear(s, _camion_front(lit), 10, 25, 0.5)
    _shear(s, _camion_flank(lit), 40, 40, -1 / 6)
    _grid(s, 32, 26, ["..ggg..", ".gwggg.", ".ggggg.", "ddddddd", ".ddddd."],
          {"g": GOLD[3] if lit else GOLD[1], "w": WHITE if lit else GOLD[2], "d": STEEL[1]})
    _finish(img, s)
    _bollard(img, lit)
    if lit:
        glare = _layer(128, 96)
        for x, half in ((29, 1), (30, 3), (31, 3), (32, 3), (33, 3), (34, 3), (35, 2), (36, 1)):
            fill_rect(glare, x, 66 - half + (x - 30) // 2, 1, 2 * half, WHITE if 30 < x < 35 else GOLD[4])
        _aura(glare, DAWN, (210, 130, 70))
        img.alpha_composite(glare)
        _sparkle(img, 33, 66, GOLD[4], True)
    return img


def _bollard(img, lit):
    """Borne de sécurité rayée, pliée par le choc ; le phare en allume la tranche."""
    s = _layer(128, 96)
    for y in range(47, 90):
        x0 = 9 + round((y - 47) * 0.13)
        for i, k in enumerate((3, 4, 3, 3, 2, 2, 2, 1, 1, 0)):
            r = GOLD if (y + i) % 14 < 7 else NIGHT
            put_px(s, x0 + i, y, GOLD[4] if lit and i > 7 and y > 58 else r[k] if r is GOLD else r[k // 2])
    fill_ellipse(s, 14, 47, 5, 2, STEEL[4])
    for pts, tone in (([(3, 92), (6, 89), (9, 93)], 3), ([(23, 93), (25, 88), (30, 89), (31, 93)], 4),
                      ([(34, 94), (36, 91), (39, 94)], 3), ([(11, 94), (13, 92), (17, 94)], 4)):
        poly(s, pts, CONCRETE[tone])
        put_px(s, pts[1][0], pts[1][1], STEEL[4])
    return _finish(img, s)


# ---------------------------------------------------------------- Vélo cargo accidenté (64x48)

VITE = ["oo....ooo", "oo...ooo.", ".oo.ooo..", ".oo.oo...", ".ooooo...", "..ooo....", "..oo....."]
KRAFT = [GOLD[0], RUST[1], RUST[2], RUST[3], ORANGE[3]]
BUCKLED = [(52, 24), (56, 25), (60, 29), (58, 33), (60, 38), (57, 43), (53, 42), (50, 37), (53, 33), (50, 28), (52, 24)]


def _parcel(s, x, y, w, h):
    """Colis de carton vu de 3/4 : dessus clair, ruban, étiquette."""
    fill_rect(s, x, y, w, h, KRAFT[2])
    fill_rect(s, x, y, w, 3, KRAFT[3])
    fill_rect(s, x, y, w, 1, KRAFT[4])
    fill_rect(s, x + w - 1, y + 3, 1, h - 3, KRAFT[1])
    fill_rect(s, x + w // 2 - 1, y, 2, h, KRAFT[4])
    fill_rect(s, x + 1, y + h - 3, 2, 2, WHITE)


def _bike(s):
    """Cadre et roues : l'arrière est intact, l'avant n'est plus rond."""
    # roue arrière intacte : pneu, jante, liseré réfléchissant, rayons
    for r, col in ((9.5, NIGHT[1]), (8.6, NIGHT[2]), (7.8, STEEL[4]), (6.8, NIGHT[0])):
        fill_ellipse(s, 13, 30, r, r, col)
    for i in range(6):
        a = 0.2 + i * math.pi / 6
        dx, dy = math.cos(a) * 6.5, math.sin(a) * 6.5
        _path(s, [(12.5 - dx, 29.5 - dy), (12.5 + dx, 29.5 + dy)], STEEL[1])
    # roue avant voilée, rayons arrachés
    _path(s, BUCKLED, NIGHT[2], 3)
    _path(s, BUCKLED, STEEL[4])
    for x, y in ((53, 28), (58, 30), (54, 39), (59, 39)):
        _path(s, [(56, 34), (x, y)], STEEL[2])
    # cadre : ombre dessous, arête claire dessus
    for pts in ([(13, 30), (25, 34), (20, 15)], [(13, 30), (21, 20), (33, 18)], [(25, 34), (32, 18)],
                [(25, 35), (48, 38), (56, 34)]):
        _path(s, pts, STEEL[3], 2)
        _path(s, [(x, y - 1) for x, y in pts], STEEL[5])
    _path(s, [(20, 17), (19, 13)], STEEL[2])
    fill_ellipse(s, 13, 30, 2, 2, STEEL[3])
    fill_ellipse(s, 25, 34.5, 3, 3, STEEL[1])
    _path(s, [(25, 34), (28, 40)], STEEL[4])
    fill_rect(s, 26, 40, 5, 2, NIGHT[3])
    # selle, potence, guidon tordu, téléphone fêlé encore allumé
    poly(s, [(13, 10), (24, 11), (23, 14), (14, 13)], NIGHT[2])
    _path(s, [(13, 10), (24, 11)], NIGHT[4])
    _path(s, [(33, 18), (30, 8)], STEEL[4], 2)
    _path(s, [(24, 5), (30, 8), (36, 5)], NIGHT[3], 2)
    fill_rect(s, 28, 2, 5, 7, NIGHT[0])
    fill_rect(s, 29, 3, 3, 5, CYAN[3])
    _path(s, [(29, 5), (31, 3)], CYAN[0])
    # porte-bagages et feu qui clignote encore
    _path(s, [(19, 19), (6, 18)], STEEL[2])
    _path(s, [(8, 18), (12, 26)], STEEL[2])
    fill_rect(s, 4, 17, 3, 3, RED[2])
    put_px(s, 4, 17, RED[3])


def _torn_box(s):
    """Caisse VITE éventrée : couvercle arraché, coin déchiré, colis qui dépasse."""
    poly(s, [(37, 15), (56, 12), (52, 24), (35, 24)], NIGHT[0])
    poly(s, [(37, 15), (56, 12), (53, 3), (39, 7)], ORANGE[1])
    _path(s, [(39, 7), (53, 3)], ORANGE[3])
    _path(s, [(40, 9), (53, 5)], ORANGE[2])
    _parcel(s, 42, 11, 8, 9)
    poly(s, [(34, 18), (42, 17), (44, 21), (47, 18), (49, 24), (53, 21), (53, 36), (35, 38)], ORANGE[2])
    poly(s, [(34, 18), (37, 18), (38, 38), (35, 38)], ORANGE[3])
    _path(s, [(35, 37), (53, 35)], ORANGE[1], 2)
    _path(s, [(34, 18), (42, 17), (44, 21), (47, 18), (49, 24), (53, 21)], WHITE)
    _grid(s, 40, 25, VITE, {"o": WHITE})


def _velo(_frame):
    """Le vélo cargo de Kael après le choc : roue voilée, caisse VITE éventrée, colis au sol."""
    img = _layer(64, 48)
    _shadow(img, 30, 41, 30, 4.5)
    _path(img, [(3, 40), (10, 42), (24, 43)], INK, 2)  # trace de freinage
    s = _layer(64, 48)
    _bike(s)
    _torn_box(s)
    _finish(img, s)
    _halo(img, 5.5, 18.5, 5.5, 5.5, RED, 190)
    for x, y, w, h in ((17, 39, 9, 7), (47, 41, 7, 6)):
        spilled = _layer(64, 48)
        _parcel(spilled, x, y, w, h)
        _finish(img, spilled)
    for x, y in ((38, 43), (41, 45), (36, 46), (58, 46), (61, 45)):  # éclats de phare
        put_px(img, x, y, CYAN[4])
    return img


# ---------------------------------------------------------------- Scooter garé (48x40)

def _scooter(_frame):
    """Scooter turquoise garé, caisson VITE, néon magenta sous le plancher."""
    img = _layer(48, 40)
    _halo(img, 24, 36, 22, 3.4, MAGENTA, 170)
    _shadow(img, 24, 36, 18, 1.8)
    s = _layer(48, 40)
    teal = [CYAN[0], CYAN[1], CYAN[2], CYAN[3]]
    for x in (9, 37):
        _wheel(s, x, 30, 6)
        fill_ellipse(s, x, 30, 1, 1, MAGENTA[2])
    _path(s, [(9, 30), (13, 13)], STEEL[4], 2)
    _path(s, [(3, 28), (4, 24), (9, 22), (14, 24)], teal[1], 2)  # garde-boue
    _path(s, [(4, 23), (9, 21)], teal[3])
    # tablier, plancher, coque arrière
    poly(s, [(11, 12), (16, 10), (20, 14), (23, 28), (17, 29), (14, 21)], teal[1])
    poly(s, [(17, 11), (20, 14), (23, 28), (20, 28)], teal[0])
    _path(s, [(11, 12), (14, 21), (16, 27)], teal[3])
    fill_rect(s, 18, 27, 13, 4, NIGHT[2])
    fill_rect(s, 18, 27, 13, 1, STEEL[3])
    fill_rect(s, 19, 31, 21, 1, MAGENTA[3])
    poly(s, [(26, 20), (42, 17), (45, 21), (44, 27), (40, 30), (29, 30), (26, 26)], teal[1])
    poly(s, [(27, 27), (44, 25), (41, 30), (29, 30)], teal[0])
    _path(s, [(26, 20), (42, 17), (45, 21)], teal[3])
    _path(s, [(28, 23), (36, 22)], teal[2])
    for x in (31, 34, 37):
        _path(s, [(x, 25), (x - 1, 27)], INK)
    poly(s, [(23, 17), (30, 15), (41, 13), (43, 16), (27, 20)], NIGHT[2])
    _path(s, [(24, 17), (30, 15), (41, 13)], NIGHT[4])
    # guidon, pare-brise, phare, rétroviseur
    poly(s, [(10, 9), (14, 1), (16, 2), (14, 9)], CYAN[2])
    _path(s, [(10, 9), (14, 1)], CYAN[4])
    _path(s, [(12, 9), (20, 8)], NIGHT[3], 2)
    fill_rect(s, 9, 10, 4, 4, GOLD[4])
    put_px(s, 9, 10, WHITE)
    # caisson de livraison
    fill_rect(s, 34, 2, 12, 11, NIGHT[2])
    _rows(s, 34, 2, 12, "43", NIGHT)
    fill_rect(s, 45, 4, 1, 9, NIGHT[1])
    _grid(s, 36, 5, VITE, {"o": ORANGE[2]})
    fill_rect(s, 44, 20, 2, 3, RED[2])
    _path(s, [(26, 31), (24, 35)], STEEL[3])
    _rim(s, MAGENTA[2], 0.45)
    return _finish(img, s)


# ---------------------------------------------------------------- Étal clandestin de Mira (2 x 64x64 : arrière, avant)

PISTOL = [".hhhhhhhh....", "hmmmmmmmhhhh.", "hmccccmmmmmdw", ".mmmmmmddd...", ".hmmd.d......", ".hmd.d.......",
          ".hmd.........", ".ddd........."]
RIFLE = ["...h...", "...m...", "...m...", "..hmd..", "...m...", "...m...", "..hmd..", ".hmmd..", ".hccd..", ".hccdm.",
         ".hccdm.", ".hccdm.", ".hmmd..", ".hmmdd.", ".hmmd.d", ".hmmdd.", "..hmd..", "..hmd..", ".hmmd..", ".hmmd..",
         ".hmmd..", ".dddd.."]


def _weapon(r):
    """Palette d'une arme laser : métal clair, cellule d'énergie de la couleur r."""
    return {"h": STEEL[5], "m": STEEL[3], "d": STEEL[1], "c": r[2], "w": r[-1]}


def _tarp(s):
    """Bâche rapiécée en pente, bord festonné."""
    tarp = [CYAN[0], lerp_color(CYAN[0], CYAN[1], 0.45), CYAN[1], lerp_color(CYAN[1], CYAN[2], 0.45)]
    for y in range(2, 15):
        inset = 5 - (y - 2) * 5 // 12
        for x in range(inset, 64 - inset):
            fold = (x - 32) / (27 + (y - 2) * 0.42) * 5 + 10
            put_px(s, x, y, tarp[(2 if int(fold) % 2 else 0) + (fold % 1 < 0.35 or y == 2)])
    for i in range(10):
        fill_ellipse(s, 3.2 + i * 6.4, 14.6, 3.2, 3, tarp[2 if i % 2 else 0])
        fill_rect(s, round(1 + i * 6.4), 14, 2, 2, tarp[3 if i % 2 else 1])
    poly(s, [(49, 5), (55, 4), (56, 10), (50, 11)], VIOLET[1])  # rustine cousue
    for x, y in ((49, 5), (52, 4), (55, 4), (49, 8), (56, 7), (50, 11), (53, 11), (56, 10)):
        put_px(s, x, y, VIOLET[3])


def _etal_back():
    """Fond de l'étal : râtelier d'armes, bâche rapiécée, enseigne MIRA."""
    img = _layer(64, 64)
    _shadow(img, 32, 61, 31, 3)
    s = _layer(64, 64)
    for x in (5, 56):
        _columns(s, x, 12, 48, "321", STEEL)
    # râtelier perforé, éclairé d'en haut par le néon
    for y in range(15, 46):
        fill_rect(s, 8, y, 48, 1, NIGHT[2] if y < 26 else NIGHT[1])
    for y in range(19, 45, 3):
        for x in range(9, 55, 3):
            put_px(s, x, y, NIGHT[0])
    fill_rect(s, 8, 15, 48, 4, NIGHT[0])
    for x, r in ((8, CYAN), (15, MAGENTA)):
        _grid(s, x, 20, RIFLE, _weapon(r))
        fill_rect(s, x + 1, 25, 5, 1, RUST[2])
        fill_rect(s, x + 1, 39, 5, 1, RUST[2])
    _grid(s, 42, 21, PISTOL, _weapon(GREEN))
    fill_rect(s, 42, 30, 13, 1, RUST[2])
    _tarp(s)
    # panneau de l'enseigne
    fill_rect(s, 13, 1, 31, 12, INK)
    fill_rect(s, 14, 2, 29, 10, NIGHT[0])
    _finish(img, s)
    _neon(img, _letters("MIRA", 16, 3, 1, 1, 4), MAGENTA, 1)
    # guirlande de diodes sous le feston
    for i in range(9):
        x, r = 7 + i * 6, (GOLD, CYAN, MAGENTA)[i % 3]
        put_px(img, x, 18, r[3])
        put_px(img, x, 19, r[2])
    return img


QR = ["ooo.ooo", "o.o.o.o", "ooo.ooo", "..o.o..", "ooo.oo.", "o.oo..o", "ooo.o.o"]
CELL = ["hssd", "hccc", "wccc", "wccc", "hccc", "hccc", "hssd"]


def _etal_front():
    """Devant de l'étal : comptoir et marchandises, posés devant la vendeuse."""
    img = _layer(64, 64)
    s = _layer(64, 64)
    for x in (1, 59):
        _columns(s, x, 15, 47, "4321", STEEL)
        fill_rect(s, x, 28, 4, 3, ORANGE[1])
        fill_rect(s, x, 28, 2, 3, ORANGE[2])
    # plateau de récupération, tôle ondulée dessous
    _rows(s, 2, 40, 60, "54431", STEEL)
    fill_rect(s, 4, 45, 56, 16, NIGHT[2])
    for x in range(4, 60):
        fill_rect(s, x, 46, 1, 15, NIGHT[int("332110"[x % 6])])
    for y, k in ((46, 0.55), (47, 0.4), (48, 0.28), (49, 0.16)):  # le néon du comptoir ruisselle sur la tôle
        for x in range(4, 60):
            s.putpixel((x, y), lerp_color(s.getpixel((x, y)), MAGENTA[2], k))
    fill_rect(s, 4, 45, 56, 1, MAGENTA[3])
    _rows(s, 4, 59, 56, "00", NIGHT)
    # pochoir : le soleil de HELIA barré à la bombe
    _helia(s, 32, 57, 5, [GOLD[1]] * 3 + [GOLD[2], GOLD[3]], 1)
    fill_rect(s, 23, 57, 18, 1, GOLD[2])
    _path(s, [(24, 58), (39, 49)], MAGENTA[2], 2)
    fill_rect(s, 27, 58, 1, 2, MAGENTA[2])
    # code à scanner et câble qui pend
    fill_rect(s, 8, 49, 9, 9, STEEL[5])
    _grid(s, 9, 50, QR, {"o": NIGHT[0]})
    _path(s, [(55, 41), (56, 48), (53, 56), (56, 60)], INK)
    # marchandises : cellules d'énergie, pistolet sur son tapis
    for i, r in enumerate((CYAN, MAGENTA, GREEN)):
        _grid(s, 6 + i * 5, 34, CELL, {"h": STEEL[5], "s": STEEL[3], "d": STEEL[1], "c": r[2], "w": r[-1]})
    fill_rect(s, 42, 40, 16, 2, NIGHT[2])
    _grid(s, 44, 33, PISTOL, _weapon(CYAN))
    return _finish(img, s)


# ---------------------------------------------------------------- Fourgon-clinique (96x80)

SHELF = ["w.gg.c.ww.r.", "w.gg.c.ww.r.", "wwggcccwwrrr"]
MED = {"w": WHITE, "g": GREEN[1], "c": CYAN[1], "r": RED[2]}


def _van_body(s):
    """Fourgon de profil : toit vu de dessus, caisse émaillée, cabine, bas de caisse."""
    _rows(s, 25, 17, 67, "544444443", STEEL)
    for x in (32, 44):  # lanterneau et ventilation
        fill_rect(s, x, 19, 8, 5, STEEL[2])
        _rows(s, x, 19, 8, "5", STEEL)
        fill_rect(s, x + 1, 21, 6, 2, STEEL[1])
    _rows(s, 25, 26, 67, "5554444444444444444444444444333333322211", STEEL)
    poly(s, [(25, 20), (15, 22), (7, 42), (4, 46), (4, 65), (25, 65)], STEEL[4])
    poly(s, [(25, 17), (17, 20), (15, 22), (25, 22)], STEEL[5])
    _path(s, [(15, 22), (7, 42), (4, 46), (4, 60)], STEEL[5])
    poly(s, [(23, 26), (17, 27), (11, 42), (23, 42)], NIGHT[1])
    poly(s, [(21, 27), (18, 27), (13, 39), (16, 39)], NIGHT[3])
    fill_rect(s, 25, 24, 1, 41, STEEL[2])
    fill_rect(s, 20, 46, 4, 1, STEEL[2])
    fill_rect(s, 4, 57, 88, 4, GREEN[1])
    fill_rect(s, 4, 57, 88, 1, GREEN[2])
    fill_rect(s, 4, 64, 88, 3, NIGHT[1])
    fill_rect(s, 4, 49, 4, 5, GOLD[4])
    fill_rect(s, 3, 60, 7, 4, STEEL[2])
    fill_rect(s, 90, 48, 2, 6, RED[2])
    poly(s, [(9, 34), (5, 34), (5, 40), (9, 39)], NIGHT[2])
    # rapiéçage : la carrosserie a servi
    fill_rect(s, 78, 35, 9, 12, STEEL[3])
    for x, y in ((79, 36), (85, 36), (79, 45), (85, 45)):
        put_px(s, x, y, STEEL[1])


def _care_window(s):
    """Guichet de soins : lumière chaude, étagères, poche de perfusion, rideau, trousse."""
    fill_rect(s, 34, 36, 38, 20, STEEL[1])
    fill_rect(s, 35, 37, 36, 18, GOLD[3])
    fill_rect(s, 35, 37, 36, 4, GOLD[2])
    fill_rect(s, 45, 40, 15, 2, WHITE)
    _grid(s, 37, 42, SHELF, MED)
    _grid(s, 56, 42, [row[2:] for row in SHELF], MED)
    fill_rect(s, 36, 45, 13, 1, GOLD[0])
    fill_rect(s, 55, 45, 12, 1, GOLD[0])
    _path(s, [(52, 41), (52, 44)], GOLD[0])
    fill_rect(s, 50, 44, 5, 6, CYAN[3])
    fill_rect(s, 51, 47, 3, 3, CYAN[2])
    _path(s, [(52, 50), (50, 54)], CYAN[1])
    fill_rect(s, 67, 37, 4, 18, GREEN[1])
    fill_rect(s, 68, 37, 1, 18, GREEN[2])
    _rows(s, 32, 55, 42, "543", STEEL)
    _rows(s, 40, 51, 7, "2333", RED)
    fill_rect(s, 43, 51, 1, 3, WHITE)
    fill_rect(s, 42, 52, 3, 1, WHITE)


def _awning(s):
    """Auvent rayé vert et blanc, bord festonné."""
    for y in range(24, 37):
        spread = (y - 24) // 3
        for x in range(33 - spread, 70 + spread):
            k = int((x - 51.5) / (18.5 + spread) * 3.5 + 3.5)
            green = k % 2 == 0
            put_px(s, x, y, (GREEN[2] if y < 26 else GREEN[1]) if green else (WHITE if y < 30 else STEEL[5]))
    for i in range(7):
        fill_ellipse(s, 32.3 + i * 6.5, 36.6, 3.3, 2.6, GREEN[1] if i % 2 == 0 else STEEL[4])


def _clinique(_frame):
    """Fourgon-clinique : guichet éclairé sous l'auvent rayé, croix verte sur le toit."""
    img = _layer(96, 80)
    _halo(img, 53, 74, 34, 5, DAWN, 120)
    _shadow(img, 48, 73, 45, 3.4)
    s = _layer(96, 80)
    _van_body(s)
    for u in (17, 82):
        fill_ellipse(s, u, 65, 9, 9, NIGHT[0])
        _wheel(s, u, 67, 7)
    _care_window(s)
    _awning(s)
    _finish(img, s)
    front = _layer(96, 80)  # perches de l'auvent, marchepied
    for x in (30, 71):
        _columns(front, x, 36, 38, "52", STEEL)
    _rows(front, 44, 68, 18, "5432", STEEL)
    _rows(front, 42, 72, 22, "4321", STEEL)
    _finish(img, front)
    # enseigne : la croix verte, sur son mât
    mast = _layer(96, 80)
    _columns(mast, 82, 17, 5, "42", STEEL)
    poly(mast, [(79, 2), (87, 2), (87, 6), (91, 6), (91, 13), (87, 13), (87, 17), (79, 17), (79, 13), (75, 13), (75, 6),
                (79, 6)], NIGHT[0])
    _finish(img, mast)
    _neon(img, [[(80, 3), (86, 3), (86, 7), (90, 7), (90, 12), (86, 12), (86, 16), (80, 16), (80, 12), (76, 12),
                 (76, 7), (80, 7), (80, 3)]], GREEN, 1)
    fill_rect(img, 82, 6, 3, 8, GREEN[2])
    fill_rect(img, 79, 9, 9, 2, GREEN[2])
    _spill(img, 83, 14, 15, GREEN[2], 0.4)
    return img


# ---------------------------------------------------------------- Bouche de métro (96x64)

IRON = [lerp_color(GREEN[0], NIGHT[1], 0.35), lerp_color(GREEN[1], NIGHT[1], 0.35),
        lerp_color(GREEN[1], STEEL[3], 0.45), lerp_color(GREEN[3], STEEL[4], 0.6)]


def _stairwell(s):
    """Trémie : parois carrelées en fuite, marches qui s'enfoncent vers une lueur violette."""
    fill_rect(s, 13, 21, 70, 41, NIGHT[0])
    steps = 9
    for i in range(steps + 1):  # parois de faïence : une assise de carreaux par marche, plus sombre vers le fond
        y, reach, k = 58 - i * 4, 1 + round(i * 1.75), min(0.92, i / steps)
        for x0, tone, seam in ((13, 3, 1), (83 - reach, 4, 0)):
            fill_rect(s, x0, y, reach, 4, lerp_color(STEEL[tone], NIGHT[0], k))
            fill_rect(s, x0, y + 3, reach, 1, lerp_color(STEEL[tone - 2], NIGHT[0], k))
            for x in range(x0 + (i % 2) * 3 + seam, x0 + reach, 6):
                fill_rect(s, x, y, 1, 4, lerp_color(STEEL[tone - 2], NIGHT[0], k))
    for i in range(steps):
        y, inset, k = 58 - i * 4, 1 + round(i * 1.75), i / steps
        w = 68 - 2 * inset
        fill_rect(s, 14 + inset, y, w, 4, lerp_color(CONCRETE[4], NIGHT[1], k))
        fill_rect(s, 14 + inset, y + 3, w, 1, lerp_color(CONCRETE[2], NIGHT[0], k))
        fill_rect(s, 14 + inset, y, w, 1, lerp_color(GOLD[3], VIOLET[0], k * 1.1))
    fill_rect(s, 31, 21, 34, 5, NIGHT[0])
    _rows(s, 34, 22, 28, "012", VIOLET)
    fill_rect(s, 40, 23, 16, 1, VIOLET[3])


def _bouche_metro(_frame):
    """Entrée de la ligne 0 : candélabres à la Guimard, marches vers une lueur violette."""
    img = _layer(96, 64)
    s = _layer(96, 64)
    fill_rect(s, 6, 18, 84, 45, CONCRETE[2])
    _rows(s, 6, 18, 84, "43", CONCRETE)
    _stairwell(s)
    for x in (6, 83):  # muret de garde
        _columns(s, x, 20, 42, "4443221", CONCRETE)
    _rows(s, 6, 61, 7, "21", CONCRETE)
    _rows(s, 83, 61, 7, "21", CONCRETE)
    _finish(img, s)
    # candélabres à la Guimard : tige végétale, globe orangé
    iron = _layer(96, 64)
    for x, d in ((8, 1), (86, -1)):
        _path(iron, [(x, 61), (x, 24), (x + d, 17), (x + 3 * d, 11)], IRON[1], 3)
        _path(iron, [(x - 1, 60), (x - 1, 24), (x + d - 1, 17), (x + 3 * d - 1, 12)], IRON[3])
        fill_rect(iron, x - 2, 56, 5, 6, IRON[1])
        _rows(iron, x - 2, 55, 5, "3", IRON)
    fill_rect(iron, 17, 2, 62, 14, IRON[1])
    _rows(iron, 17, 2, 62, "3", IRON)
    _finish(img, iron)
    lamps = _layer(96, 64)
    for x in (10, 85):
        fill_ellipse(lamps, x + 0.5, 7, 3, 4, ORANGE[2])
        fill_rect(lamps, x - 1, 5, 2, 4, GOLD[4])
        fill_rect(lamps, x + 1, 5, 1, 4, GOLD[3])
    _aura(lamps, EMBER)
    img.alpha_composite(lamps)
    fill_rect(img, 19, 4, 58, 10, NIGHT[0])
    _neon(img, _letters("LIGNE", 24, 6, 1, 1, 3), CYAN, 1)
    fill_ellipse(img, 66, 9, 5, 5, VIOLET[2])
    for pts in _letters("0", 64, 6, 1, 1, 0):
        _path(img, pts, WHITE)
    return img


# ---------------------------------------------------------------- Hologramme publicitaire (4 x 64x96)

# Traits du visage (20 x 17) : paupières closes de bonheur ; la version détraquée ouvre les yeux.
SMILE = ["..bbbb........bbbb..", ".b....b......b....b.", "....................", "....................",
         "...ddd........ddd...", "..d...d......d...d..", ".d.....d....d.....d.", "....................",
         ".........s..........", ".........s..........", "..c......sss.....c..", ".ccc............ccc.",
         ".....d........d.....", ".....dWWWWWWWWd.....", "......dWWWWWWd......", ".......drrrrd.......",
         "........dddd........"]
GRIN = [".b....b......b....b.", "..bbbb........bbbb..", "....................", "..dddd........dddd..",
        ".dKKKKd......dKKKKd.", ".dKCCKd......dKCCKd.", ".dKCCKd......dKCCKd.", ".dKKKKd......dKKKKd.",
        "..dddd...s....dddd..", ".........s..........", "..d......sss.....d..", "..dd............dd..",
        "..dWd..........dWd..", "...dWWWdWWWWdWWWd...", "....dWWdWWWWdWWd....", ".....ddWWWWWWdd.....",
        ".......dddddd......."]
FACE = {"b": GOLD[1], "d": rgba("#6b2a3c"), "s": GOLD[2], "c": CORAL[2], "W": WHITE, "r": RED[2], "K": NIGHT[0],
        "C": CYAN[3]}


def _advert_face(glitch):
    """Mannequin d'AUBE+ : visage parfait, carré violet, robe blanche, baigné de lumière."""
    s = _layer(64, 96)
    # carré : masse sombre derrière la nuque, mèches qui rentrent sous la mâchoire
    fill_ellipse(s, 32, 24, 16, 15, VIOLET[0])
    poly(s, [(16, 24), (24, 24), (24, 38), (27, 42), (23, 44), (18, 42), (15, 36)], VIOLET[0])
    poly(s, [(47, 24), (40, 24), (40, 38), (37, 42), (41, 44), (46, 42), (49, 36)], VIOLET[0])
    # cou, épaules
    fill_ellipse(s, 32, 58, 18, 10, STEEL[4])
    fill_ellipse(s, 30, 57.5, 15, 9, WHITE)
    poly(s, [(27, 40), (36, 40), (36, 49), (32, 54), (27, 49)], GOLD[2])
    poly(s, [(27, 43), (31, 43), (31, 52), (27, 49)], GOLD[3])
    s.paste((0, 0, 0, 0), (12, 56, 52, 70))
    # visage : trois tons, lumière en haut à gauche
    fill_ellipse(s, 32, 30, 11, 13.5, GOLD[2])
    fill_ellipse(s, 31, 29.5, 10.5, 13, GOLD[3])
    fill_ellipse(s, 30, 28, 8.5, 11, GOLD[4])
    # frange balayée et mèches éclairées
    poly(s, [(17, 30), (17, 20), (23, 12), (32, 9), (41, 12), (47, 20), (47, 32), (43, 26), (39, 20), (31, 17),
             (26, 20), (22, 25), (21, 33)], VIOLET[1])
    poly(s, [(17, 30), (21, 27), (22, 39), (19, 41), (16, 36)], VIOLET[1])
    for tone, pts in ((2, [(19, 24), (24, 16), (31, 13)]), (2, [(21, 24), (26, 17), (33, 15)]),
                      (2, [(18, 28), (18, 37), (20, 41)]), (2, [(37, 13), (43, 19), (45, 27)]),
                      (3, [(22, 19), (27, 14)]), (1, [(46, 34), (45, 40)]), (3, [(40, 15), (43, 20)])):
        _path(s, pts, VIOLET[tone])
    _grid(s, 22, 24, GRIN if glitch else SMILE, FACE)
    return s


def _scanned(holo, frame):
    """Trame de balayage : une ligne sur trois s'efface à demi."""
    for y in range(holo.height):
        k = 0.66 if (y + frame) % 3 == 0 else 0.96
        row = holo.crop((0, y, holo.width, y + 1))
        row.putalpha(row.getchannel("A").point(lambda a, k=k: int(a * k)))
        holo.paste(row, (0, y))


def _projector(img):
    """Socle projecteur au ras du sol : tambour d'acier, anneau d'or, lentille, trois buses."""
    s = _layer(*img.size)
    fill_ellipse(s, 32, 89, 19, 5.5, STEEL[1])
    fill_ellipse(s, 32, 86.5, 19, 5.5, STEEL[2])
    fill_ellipse(s, 31, 86, 17.5, 4.6, STEEL[3])
    for x in range(16, 40):
        put_px(s, x, 86 - round(4.6 * math.sqrt(max(0, 1 - ((x - 31) / 17.5) ** 2))), STEEL[5])
    fill_ellipse(s, 32, 86.5, 13, 3.6, NIGHT[0])
    fill_ellipse(s, 32, 86.5, 11.5, 2.8, GOLD[2])
    fill_ellipse(s, 32, 86.5, 8, 1.8, GOLD[4])
    for x in (17, 31, 45):
        fill_rect(s, x, 90 + (x == 31), 3, 1, GOLD[3])
    return _finish(img, s)


def _holo_pub(frame):
    """Hologramme AUBE+ ; à l'image 2 la vidéo décroche et le sourire ouvre les yeux."""
    glitch = frame == 2
    holo = _layer(64, 96)
    fill_ellipse(holo, 32, 30, 24, 24, GOLD[3])
    fill_ellipse(holo, 32.5, 31, 23.5, 23, GOLD[2])
    for y, h in ((38, 1), (42, 1), (46, 2), (51, 3)):
        holo.paste((0, 0, 0, 0), (0, y, 64, y + h))
    holo.alpha_composite(_advert_face(glitch))
    holo = _fringed(holo, 2 if glitch else 1)
    for i in range(-10, 3):  # pas de rayon vers le bas : le texte y est
        a = i * math.tau / 16
        tip = 27 + 2 * ((i + frame) % 2)
        _path(holo, [(31.5 + math.cos(a) * r, 29.5 + math.sin(a) * r) for r in (26, tip)], GOLD[3])
    holo = holo.crop((0, -2, 64, 94))
    title = _layer(64, 96)
    _bold(title, _letters("AUBE+", 6, 61, 1.5, 2, 5), GOLD[4])
    holo.alpha_composite(_fringed(title, 1) if glitch else title)
    if glitch:
        _slip(holo, ((13, 3, 4), (21, 3, -5), (41, 4, 5), (64, 3, -4)))
    _scanned(holo, frame)
    _aura(holo, DAWN, (110, 80, 60))
    img = _layer(64, 96)
    poly(img, [(23, 86), (40, 86), (50, 46), (13, 46)], _alpha(GOLD[1], 90))
    poly(img, [(27, 86), (36, 86), (42, 46), (21, 46)], _alpha(GOLD[2], 90))
    img.alpha_composite(holo)
    _halo(img, 32, 89, 31, 6.5, DAWN, 130)
    return _projector(img)


def _slip(img, bands):
    """Décrochage vidéo : des bandes (y, hauteur, décalage) glissent de côté."""
    for y, h, dx in bands:
        band = img.crop((0, y, img.width, y + h))
        img.paste((0, 0, 0, 0), (0, y, img.width, y + h))
        img.paste(band, (dx, y))


# ---------------------------------------------------------------- Banc (64x32) et poubelles (2 x 32x32)

def _banc(_frame):
    """Banc public dernier cri : accoudoirs anti-sieste, une couverture et un gobelet oubliés."""
    img = _layer(64, 32)
    _shadow(img, 32, 28, 30, 2.6)
    s = _layer(64, 32)
    wood = [lerp_color(c, NIGHT[2], 0.3) for c in RUST] + [RUST[3]]
    for x in (9, 52):
        _columns(s, x, 2, 26, "432", STEEL)
        _rows(s, x - 2, 27, 7, "32", STEEL)
    for y in (2, 6, 10):  # dossier
        _rows(s, 4, y, 56, "4321", wood)
        fill_rect(s, 4, y + 3, 56, 1, INK)
    for i, y in enumerate((14, 17, 20)):  # assise vue de dessus
        _rows(s, 3, y, 58, "433", wood)
        fill_rect(s, 3, y + 2, 58, 1, wood[1])
    fill_rect(s, 3, 23, 58, 2, wood[0])
    for x in (4, 22, 41, 58):  # accoudoirs dorés
        _columns(s, x, 11, 12, "42", GOLD[:4] + [GOLD[3]])
        fill_rect(s, x, 11, 2, 1, GOLD[4])
    poly(s, [(43, 14), (55, 14), (57, 21), (56, 25), (46, 25), (42, 21)], VIOLET[1])
    for tone, pts in ((3, [(43, 14), (55, 14)]), (2, [(44, 17), (55, 18)]), (0, [(43, 20), (56, 21)])):
        _path(s, pts, VIOLET[tone])
    _columns(s, 12, 13, 6, "4433", STEEL)
    fill_rect(s, 12, 12, 4, 1, ORANGE[2])
    fill_rect(s, 12, 15, 4, 1, ORANGE[2])
    return _finish(img, s)


def _bag(img, cx, cy, rx, ry, r):
    """Sac-poubelle noué, affaissé : masse sombre, plis et reflets de plastique mouillé."""
    s = _layer(*img.size)
    for shade, k in ((r[0], 0), (r[1], 1), (r[2], 2.5)):
        fill_ellipse(s, cx - k * 0.5, cy - k * 0.4, rx - k, ry - k, shade)
    fill_rect(s, cx - rx + 1, cy + 1, 2 * rx - 2, ry - 2, r[1])
    top = cy - ry
    for x, y in ((cx - 2, top - 1), (cx - 1, top), (cx, top), (cx + 1, top - 1)):  # oreilles du nœud
        put_px(s, x, y, r[3])
    for dx in (-4, 0, 3):
        _path(s, [(cx - 1, top + 2), (cx + dx, cy + 1)], r[0])
    _path(s, [(cx - rx + 2, cy), (cx - rx + 3, cy - 2), (cx - rx + 5, cy - 4)], r[4])
    put_px(s, cx + 2, cy - 3, r[4])
    _finish(img, s)


def _bins(img):
    """Bac vert qui déborde et poubelle de rue cabossée."""
    _bag(img, 10, 8, 6, 5, NIGHT)
    s = _layer(32, 32)
    poly(s, [(2, 11), (16, 11), (15, 28), (4, 28)], BOX_GREEN[2])
    _columns(s, 3, 13, 14, "43", BOX_GREEN)
    poly(s, [(13, 12), (16, 12), (15, 28), (12, 28)], BOX_GREEN[1])
    _rows(s, 2, 10, 15, "43", BOX_GREEN)
    for x in (7, 10):
        fill_rect(s, x, 16, 1, 10, BOX_GREEN[1])
    for x in (5, 14):
        fill_ellipse(s, x, 28.5, 1.8, 1.8, NIGHT[0])
    _finish(img, s)
    can = _layer(32, 32)
    _columns(can, 19, 16, 13, "34432211", STEEL)
    for y in (19, 25):
        fill_rect(can, 19, y, 8, 1, STEEL[1])
    poly(can, [(18, 13), (20, 11), (25, 10), (28, 13)], STEEL[4])
    _rows(can, 18, 14, 10, "32", STEEL)
    fill_rect(can, 22, 9, 3, 1, STEEL[5])
    _finish(img, can)


def _junk(img):
    """Deux sacs et un vieux moniteur qui grésille encore."""
    _bag(img, 22, 13, 8, 7, NIGHT)
    _bag(img, 8, 20, 7, 7, [lerp_color(a, b, 0.4) for a, b in zip(NIGHT, VIOLET)])
    s = _layer(32, 32)
    fill_rect(s, 13, 17, 15, 12, STEEL[2])
    _rows(s, 13, 17, 15, "4", STEEL)
    fill_rect(s, 27, 18, 1, 11, STEEL[1])
    fill_rect(s, 15, 19, 11, 8, NIGHT[0])
    for y in range(19, 27):
        for x in range(15, 26):
            n = hash2d(x // 2, y, 9) % 7
            if n < 3:
                put_px(s, x, y, (CYAN[2], MAGENTA[2], CYAN[0])[n])
    _path(s, [(17, 26), (20, 22), (25, 20)], INK)
    _finish(img, s)


def _poubelles(kind):
    """0 bac et poubelle de rue ; 1 sacs et vieux moniteur."""
    img = _layer(32, 32)
    _shadow(img, 16, 29, 14, 2.4)
    (_bins, _junk)[kind](img)
    return img


# ---------------------------------------------------------------- Écriture des bandes

# id : (dessin d'une image, nombre d'images, largeur, hauteur)
PROPS = {
    "borne": (_borne, 4, 32, 64),
    "caisse": (_caisse, 2, 32, 32),
    "fissure": (_fissure, 6, 48, 64),
    "echo": (_echo, 4, 32, 32),
    "sortie_haut": (_sortie(None), 4, 32, 32),
    "sortie_bas": (_sortie(Image.Transpose.ROTATE_180), 4, 32, 32),
    "sortie_gauche": (_sortie(Image.Transpose.ROTATE_90), 4, 32, 32),
    "sortie_droite": (_sortie(Image.Transpose.ROTATE_270), 4, 32, 32),
    "grille": (_grille, 2, 64, 48),
    "lampadaire": (_lampadaire, 2, 32, 80),
    "brasero": (_brasero, 4, 32, 48),
    "terminal": (_terminal, 2, 32, 48),
    "enseigne": (_enseigne, 4, 64, 48),
    "distributeur": (_distributeur, 2, 32, 48),
    "conteneur": (_conteneur, 3, 96, 64),
    "camion": (_camion, 2, 128, 96),
    "velo": (_velo, 1, 64, 48),
    "scooter": (_scooter, 1, 48, 40),
    "etal": (lambda i: (_etal_back, _etal_front)[i](), 2, 64, 64),
    "clinique": (_clinique, 1, 96, 80),
    "bouche_metro": (_bouche_metro, 1, 96, 64),
    "holo_pub": (_holo_pub, 4, 64, 96),
    "banc": (_banc, 1, 64, 32),
    "poubelles": (_poubelles, 2, 32, 32),
}


def build_all(root: str) -> None:
    """Écrit chaque bande du lot A dans assets/props/."""
    out = os.path.join(root, "assets", "props")
    os.makedirs(out, exist_ok=True)
    for prop_id, (draw, count, w, h) in PROPS.items():
        frames = [draw(i) for i in range(count)]
        assert all(f.size == (w, h) for f in frames), prop_id
        strip(frames, w, h).save(os.path.join(out, prop_id + ".png"))


if __name__ == "__main__":
    build_all(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
