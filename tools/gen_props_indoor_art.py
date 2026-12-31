"""Décors du lot B (métro, hôpital, nef, tour) : bandes assets/props/<id>.png ancrées en bas au centre."""

import math
import os

from art_common import (
    CORAL, CYAN, GOLD, GREEN, INK, MAGENTA, NIGHT, ORANGE, RED, RUST, STEEL, VIOLET, WHITE,
    fill_ellipse, fill_rect, hash2d, lerp_color, poly, put_px, strip,
)
from gen_props_art import (
    DAWN, _alpha, _aura, _columns, _depth, _finish, _fringed, _grid, _halo, _helia, _layer, _path, _rows, _scanned,
    _shadow, _spill, _text,
)


# ---------------------------------------------------------------- Outils propres au lot

def _pick(r, v):
    """Ton de la rampe r pour une clarté v de 0 à 1 : des paliers nets, jamais de dégradé."""
    return r[max(0, min(len(r) - 1, int(v * len(r))))]


# Chiffres et capitales de 3 x 5 ; les lettres accentuées dépassent vers le haut.
TINY = {
    "0": "ooo o.o o.o o.o ooo", "1": "oo. .o. .o. .o. ooo", "2": "ooo ..o ooo o.. ooo", "6": "ooo o.. ooo o.o ooo",
    ":": ". o . o .", " ": "..", "A": "ooo o.o ooo o.o o.o", "É": "..o .o. ooo o.. oo. o.. ooo", "I": "o o o o o",
    "L": "o.. o.. o.. o.. ooo", "N": "o..o oo.o o.oo o..o o..o", "O": "ooo o.o o.o o.o ooo", "R": "oo. o.o oo. o.o o.o",
    "S": "ooo o.. ooo ..o ooo", "T": "ooo .o. .o. .o. .o.",
}


def _tiny(s, x, y, text, col):
    """Petit texte ; y est la ligne haute des capitales."""
    for ch in text:
        rows = TINY[ch].split()
        _grid(s, x, y + 5 - max(5, len(rows)), rows, {"o": col})
        x += len(rows[0]) + 1


def _annulus(img, cx, cy, r0, r1, paint):
    """Couronne vue de face : paint(angle en tours, écart -1..1 à la ligne médiane) donne la couleur ou None."""
    for y in range(max(0, int(cy - r1)), min(img.height, int(cy + r1) + 2)):
        for x in range(max(0, int(cx - r1)), min(img.width, int(cx + r1) + 2)):
            dx, dy = x + 0.5 - cx, y + 0.5 - cy
            d = math.hypot(dx, dy)
            if r0 <= d <= r1:
                col = paint(math.atan2(dy, dx) / math.tau % 1, (2 * d - r0 - r1) / (r1 - r0))
                if col:
                    img.putpixel((x, y), col)


def _torus(r, bias=0.45):
    """Matière d'un anneau rond éclairé d'en haut à gauche, pour _annulus."""
    def paint(turn, side):
        """Clarté selon l'orientation locale de la surface."""
        a = turn * math.tau
        return _pick(r, bias - 0.5 * side * (0.6 * math.cos(a) + 0.8 * math.sin(a)))
    return paint


def _drum(s, cx, cy, rx, ry, h, r, lid, trims=()):
    """Cylindre vu de trois quarts : chant de h pixels, dessus en ellipses emboîtées, filets (rang, rampe)."""
    for x in range(round(cx - rx), round(cx + rx)):
        u = abs((x + 0.5 - cx + rx * 0.3) / rx)
        y = round(cy + ry * math.sqrt(max(0, 1 - ((x + 0.5 - cx) / rx) ** 2)))
        fill_rect(s, x, y, 1, h, _pick(r, 0.95 - 0.8 * u))
        for rank, trim in trims:
            put_px(s, x, y + rank, _pick(trim, 0.95 - 0.8 * u))
    for k, col in lid:
        fill_ellipse(s, cx, cy, rx * k, ry * math.sqrt(k), col)


def _orbit(cx, cy, a, b, tilt, t):
    """Point d'un anneau incliné ; t en tours, de 0 à 0,5 pour la moitié qui passe devant."""
    u, v = a * math.cos(t * math.tau), b * math.sin(t * math.tau)
    return cx + u * math.cos(tilt) - v * math.sin(tilt), cy + u * math.sin(tilt) + v * math.cos(tilt)


def _tear(size, spine, branches, frame):
    """Déchirure de Rémanence : nuit étoilée cernée de blanc, lézardes, franges cyan et magenta.

    spine = (x, y, demi-largeur) de haut en bas."""
    s = _layer(*size)
    for pts in branches:
        _path(s, pts, WHITE)
    rift = _layer(*size)
    poly(rift, [(x - w, y) for x, y, w in spine] + [(x + w, y) for x, y, w in reversed(spine)], WHITE)
    depth = _depth(rift)
    for y in range(size[1]):
        for x in range(size[0]):
            if depth[y, x] > 1:
                star = hash2d(x, y, 5) % 11 == 0
                rift.putpixel((x, y), (VIOLET[3] if (x + y + frame) % 3 else WHITE) if star else
                              VIOLET[0] if depth[y, x] == 2 else NIGHT[0])
    s.alpha_composite(rift)
    return _fringed(s, 1)


# Pans du prisme de gauche à droite, pour (couronne, ceinture, culasse) : cyan, cœur blanc, magenta.
FACETS = [(CYAN[3], CYAN[2], CYAN[1]), (WHITE, CYAN[4], CYAN[3]), (WHITE, WHITE, MAGENTA[4]),
          (MAGENTA[4], MAGENTA[3], MAGENTA[2]), (MAGENTA[3], MAGENTA[2], VIOLET[2])]


def _prism(s, cx, cy, rx, h, turn):
    """Prisme de mémoire à six pans ; turn (0 à 1) le fait tourner d'un pan, la boucle est sans couture."""
    for y in range(math.floor(cy - h / 2), math.ceil(cy + h / 2)):
        v = (y + 0.5 - cy) / h + 0.5
        if not 0 < v < 1:
            continue
        half, part = (rx * v / 0.3, 0) if v < 0.3 else (rx, 1) if v < 0.6 else (rx * (1 - v) / 0.4, 2)
        for x in range(math.floor(cx - half), math.ceil(cx + half)):
            u = (x + 0.5 - cx) / max(half, 0.5)
            if abs(u) <= 1:
                pan = math.floor(math.acos(-u) / math.pi * 3 + turn) + 0.5 - turn
                facing = -math.cos(min(1.0, max(0.0, pan / 3)) * math.pi)  # -1 à gauche, 1 à droite
                put_px(s, x, y, FACETS[min(4, int((facing + 1) * 2.5))][part])


# ---------------------------------------------------------------- ZÉRO, le premier lecteur de prismes (4 x 64x80)

OLD_IVORY = [NIGHT[1], lerp_color(STEEL[1], RUST[1], 0.3), lerp_color(STEEL[2], GOLD[2], 0.25),
             lerp_color(STEEL[3], GOLD[3], 0.4), lerp_color(STEEL[4], GOLD[4], 0.6), GOLD[4]]
ZERO = ["........o.................", ".......o..................", "ooooo..ooooo..oooo....ooo.",
        "....o..o......o...o..o...o", "...o...o......o...o..o...o", "..o....oooo...oooo...o...o",
        ".o.....o......o.o....o...o", "o......o......o..o...o...o", "ooooo..ooooo..o...o...ooo."]


def _dial(s, cx, cy, turn):
    """Cadran à aiguille cerclé de laiton."""
    for r, off, col in ((5.5, 0, GOLD[1]), (4.9, 0.5, GOLD[3]), (4.2, 0, INK), (3.6, 0, CYAN[0])):
        fill_ellipse(s, cx - off, cy - off, r, r, col)
    a = math.pi * (1.2 + turn * 0.6)
    _path(s, [(cx - 0.5, cy + 1), (cx - 0.5 + math.cos(a) * 3.4, cy + 1 + math.sin(a) * 3.4)], CYAN[4])


def _lecteur_body(s, frame):
    """Socle à la plaque émaillée, fût de laiton cannelé, tête : deux cadrans, une grille d'où sort la voix."""
    _rows(s, 7, 59, 50, "5544", OLD_IVORY)
    _rows(s, 7, 63, 50, "33333322222211", OLD_IVORY)
    fill_rect(s, 53, 63, 4, 14, OLD_IVORY[1])
    fill_rect(s, 7, 63, 1, 14, OLD_IVORY[4])
    _columns(s, 21, 45, 15, "3441332132213221211010", GOLD)
    for y, x, w in ((45, 18, 28), (57, 18, 28)):
        _rows(s, x, y, w, "431", GOLD)
    fill_rect(s, 13, 63, 38, 13, GOLD[1])  # plaque ZÉRO, violette comme la ligne
    _rows(s, 13, 63, 38, "4", GOLD)
    fill_rect(s, 14, 64, 36, 11, VIOLET[1])
    _rows(s, 14, 74, 36, "0", VIOLET)
    _grid(s, 19, 64, ZERO, {"o": WHITE})
    _rows(s, 12, 30, 40, "5554", OLD_IVORY)
    _rows(s, 11, 34, 42, "4444443333", OLD_IVORY)
    fill_rect(s, 50, 34, 3, 10, OLD_IVORY[2])
    fill_rect(s, 11, 34, 1, 10, OLD_IVORY[5])
    _rows(s, 11, 44, 42, "21", GOLD)
    for i in range(3):
        fill_rect(s, 28, 36 + i * 3, 8, 1, INK)
        fill_rect(s, 28, 37 + i * 3, 8, 1, OLD_IVORY[5])
    for x, phase in ((20, 0), (44, 2)):
        _dial(s, x, 39, (0.1, 0.45, 0.8, 0.5)[(frame + phase) % 4])


def _lecteur_wear(s):
    """L'âge et la débrouille : émail écaillé, fêlure, rallonge et câble pirates."""
    for x, y, w in ((13, 42, 2), (45, 31, 4), (47, 32, 2), (8, 60, 3), (8, 61, 2), (53, 70, 3), (54, 71, 2)):
        fill_rect(s, x, y, w, 1, OLD_IVORY[1])
        put_px(s, x + w - 1, y, RUST[2])
    _path(s, [(41, 46), (39, 49), (41, 51), (40, 54)], OLD_IVORY[1])
    _path(s, [(12, 41), (8, 46), (9, 51), (20, 54), (43, 51)], INK, 3)
    _path(s, [(12, 41), (8, 46), (9, 51), (20, 54), (43, 51)], ORANGE[1], 2)
    _path(s, [(11, 41), (8, 45), (9, 50), (20, 53), (43, 50)], ORANGE[2])
    fill_rect(s, 43, 47, 5, 9, (0, 0, 0, 0))  # le câble tourne derrière le fût
    _path(s, [(52, 37), (57, 41), (57, 50), (54, 57), (58, 64), (58, 74)], INK, 3)
    _path(s, [(52, 37), (57, 41), (57, 50), (54, 57), (58, 64), (58, 74)], CYAN[2])


def _lecteur(frame):
    """ZÉRO : un prisme fantôme tourne dans l'anneau et indique ce que la machine attend ; image 4, éteint."""
    img = _layer(64, 80)
    _halo(img, 32, 75, 31, 4.6, CYAN, 170)
    _shadow(img, 32, 76, 28, 3)
    s = _layer(64, 80)
    _lecteur_body(s, frame)
    _lecteur_wear(s)
    _finish(img, s)
    ring = _layer(64, 80)
    _annulus(ring, 32, 16.6, 11.6, 15.6, _torus(GOLD, 0.5))
    for i in range(8):
        a = (i + 0.5) * math.tau / 8
        x, y = round(31 + math.cos(a) * 13.4), round(15.6 + math.sin(a) * 13.4)
        fill_rect(ring, x, y, 2, 2, CYAN[0] if frame == 4 else WHITE if (i - frame) % 4 == 0 else CYAN[1])
    for y, half, col in ((29, 6, GOLD[1]), (28, 5, GOLD[2]), (27, 4, GOLD[3]), (26, 3, CYAN[4])):
        fill_rect(ring, 32 - half, y, 2 * half, 1, col)
    _finish(img, ring)
    lens = _layer(64, 80)
    fill_ellipse(lens, 32, 16.6, 10.6, 10.6, _alpha(CYAN[1], 90))
    _annulus(lens, 32, 16.6, 8.4, 9.8, lambda turn, _: _alpha(CYAN[4], 200) if 0.54 < turn < 0.7 else None)
    img.alpha_composite(lens)
    if frame == 4:
        return img
    ghost = _layer(64, 80)
    _prism(ghost, 32, 15.5, 5.5, 19, frame / 4)
    _scanned(ghost, frame)
    _aura(ghost, CYAN, (105, 80))
    img.alpha_composite(ghost)
    return img


# ---------------------------------------------------------------- Rame abandonnée de la ligne 0 (2 x 160x72)

TAG_LOU = [[(52, 32), (52, 52), (62, 52)], [(72, 33), (67, 37), (66, 46), (70, 52), (77, 52), (81, 46), (80, 37), (75, 33),
           (72, 33)], [(86, 32), (85, 47), (89, 52), (94, 52), (98, 47), (98, 32)]]
TAG_VIDE = [[(123, 42), (126, 53), (129, 42)], [(133, 42), (133, 53)], [(137, 42), (137, 53), (142, 51), (143, 45), (137, 42)],
            [(153, 42), (147, 42), (147, 53), (153, 53)], [(147, 47), (151, 47)]]
# Ceux qui attendent encore : chapeau, chignon ; et celui qui se tient dans la porte.
RIDERS = [["..oooo..", "..oooo..", "oooooooo", "..oooo..", "..oooo..", "...oo...", ".oooooo.", "oooooooo", "oooooooo",
           "oooooooo", "oooooooo", "oooooooo"],
          ["....oo..", ".ooooo..", "oooooo..", "oooooo..", ".oooo...", "..oo....", ".ooooo..", "ooooooo.", "ooooooo.",
           "ooooooo.", "ooooooo.", "ooooooo."]]
STANDING = ["..aaa..", ".aaaaa.", ".aaaaa.", ".aaaaa.", "..aaa..", "...a...", ".aaaaa.", "aaaaaaa", "aaaaaaa", "aaaaaaa",
            "aaaaaaa", "abbbbba", "abbbbba", "abbbbba", ".bbbbb.", ".bbbbb.", ".bb.bb.", ".bb.bb.", ".bb.bb.", ".cc.cc.",
            ".cc.cc.", ".cc.cc.", ".cc.cc.", ".cc.cc."]
SPIRIT = {"a": WHITE, "b": CYAN[4], "c": CYAN[3]}


def _rame_glass(s, x, y, w, h, lit, rider=None):
    """Vitre aux coins arrondis : nuit et reflets, ou lumière chaude et silhouette assise."""
    fill_rect(s, x, y, w, h, INK)
    fill_rect(s, x + 1, y + 1, w - 2, h - 2, GOLD[3] if lit else NIGHT[1])
    if lit:
        fill_rect(s, x + 1, y + 1, w - 2, 2, GOLD[4])
        fill_rect(s, x + 1, y + h - 4, w - 2, 3, GOLD[2])
        if rider is not None:
            _grid(s, x + (3, 8)[rider], y + h - 13, RIDERS[rider], {"o": VIOLET[0]})
    else:
        for k, col in ((0, NIGHT[3]), (1, NIGHT[2]), (4, NIGHT[2])):
            for j in range(h - 2):
                if x < x + 2 + k + (h - j) // 2 < x + w - 1:
                    put_px(s, x + 2 + k + (h - j) // 2, y + 1 + j, col)
    for cx, cy in ((x, y), (x + w - 1, y), (x, y + h - 1), (x + w - 1, y + h - 1)):
        put_px(s, cx, cy, STEEL[2])


def _rame_door(s, x, lit, gap):
    """Porte à deux vantaux, bloquée à gap pixels d'ouverture ; allumée, quelqu'un se tient dans l'embrasure."""
    fill_rect(s, x, 17, 22, 40, INK)
    if gap:
        fill_rect(s, x + 11 - gap, 18, 2 * gap, 38, GOLD[3] if lit else NIGHT[0])
        if lit:
            fill_rect(s, x + 11 - gap, 18, 2 * gap, 5, GOLD[4])
            fill_rect(s, x + 11 - gap, 50, 2 * gap, 6, GOLD[2])
            ghost = _layer(*s.size)
            _grid(ghost, x + 7, 31, STANDING, SPIRIT)
            s.alpha_composite(_fringed(ghost, 1))
    for x0 in (x + 1 - gap // 2, x + 12 + gap // 2):
        left, right = max(x + 1, x0), min(x + 21, x0 + 9)
        fill_rect(s, left, 18, right - left, 38, STEEL[3])
        fill_rect(s, left, 18, 1, 38, STEEL[4])
        fill_rect(s, right - 1, 18, 1, 38, STEEL[2])
        fill_rect(s, left, 39, right - left, 5, VIOLET[1])
        _rame_glass(s, left + 1, 21, right - left - 2, 15, lit)


def _rame_shell(s, lit):
    """Toit, flanc émaillé au bandeau violet, cabine, bogies."""
    poly(s, [(13, 6), (10, 15), (4, 38), (3, 56), (24, 56), (24, 15), (16, 6)], STEEL[4])
    _rows(s, 14, 5, 143, "4332222222", STEEL)
    _path(s, [(13, 6), (10, 14)], STEEL[5])
    for x in (26, 74, 122):  # climatiseurs
        _rows(s, x, 3, 24, "544221", STEEL)
        for k in range(3, 22, 3):
            fill_rect(s, x + k, 5, 1, 3, STEEL[1])
    _rows(s, 10, 15, 147, "5444444444444444444444443333333333333322221", STEEL)
    fill_rect(s, 4, 39, 153, 5, VIOLET[1])
    fill_rect(s, 4, 39, 153, 1, VIOLET[2])
    for i in range(16):  # coulures sous la gouttière
        x = 12 + hash2d(i, 3, 21) % 142
        fill_rect(s, x, 16, 1, 3 + hash2d(i, 4, 21) % 18, STEEL[3])
    for x in range(4, 157):  # bas de caisse rongé
        n = hash2d(x // 3, 1, 7) % 5
        fill_rect(s, x, 57 - n // 2, 1, 1 + n // 2, RUST[1] if n > 2 else STEEL[1])
    poly(s, [(11, 17), (9, 17), (5, 37), (11, 37)], NIGHT[1])
    _path(s, [(9, 20), (7, 35)], NIGHT[4])
    fill_rect(s, 3, 57, 154, 3, NIGHT[0])
    for x in (30, 111):
        fill_rect(s, x - 8, 59, 34, 4, NIGHT[2])
        fill_rect(s, x - 8, 59, 34, 1, STEEL[1])
        for cx in (x, x + 18):
            for r, col in ((5.5, NIGHT[1]), (4.5, STEEL[2]), (3.5, STEEL[1]), (1.5, STEEL[4])):
                fill_ellipse(s, cx, 62, r, r, col)
    for x, w in ((58, 14), (75, 10), (88, 12)):
        _rows(s, x, 59, w, "321110", STEEL)
    # feux et pastille de ligne
    fill_rect(s, 3, 47, 4, 4, INK)
    fill_rect(s, 3, 48, 3, 2, WHITE if lit else STEEL[1])
    fill_rect(s, 4, 53, 3, 2, RED[2] if lit else RED[0])
    fill_ellipse(s, 17, 49.5, 5, 5, WHITE)
    fill_ellipse(s, 17, 49.5, 4, 4, VIOLET[1])
    _grid(s, 15, 47, ["ooo", "o.o", "o.o", "o.o", "ooo"], {"o": WHITE})


def _spray(s, strokes, tones, thickness, drips):
    """Graffiti : lettres rondes cernées d'encre, dégradé en trois bandes, reflet, coulures."""
    tag = _layer(*s.size)
    for pts in strokes:
        _path(tag, pts, WHITE, thickness)
    _, top, _, low = tag.getbbox()
    for y in range(top, low):
        band = _layer(s.width, 1)
        band.paste(tones[(y - top) * 3 // (low - top)], (0, 0), tag.crop((0, y, s.width, y + 1)))
        tag.paste(band, (0, y))
    for x, y, n in drips:
        fill_rect(tag, x, y, 1, n, tones[2])
    for pts in strokes:
        _path(tag, [(x - 1, y - 1) for x, y in pts], tones[3])
    shade = _layer(*s.size)
    _finish(shade, tag)
    _finish(s, shade)


def _rame_wounds(s):
    """Vitre étoilée, fenêtre condamnée par deux planches."""
    for pts in ([(131, 27), (127, 21)], [(131, 27), (137, 22)], [(131, 27), (136, 34)], [(131, 27), (125, 32)],
                [(131, 27), (130, 35)]):
        _path(s, pts, STEEL[4])
    fill_rect(s, 130, 26, 3, 3, INK)
    for y0, y1 in ((23, 21), (30, 31)):
        plank = _layer(*s.size)
        poly(plank, [(139, y0), (155, y1), (155, y1 + 4), (139, y0 + 4)], RUST[1])
        _path(plank, [(139, y0), (155, y1)], RUST[3])
        _path(plank, [(139, y0 + 1), (155, y1 + 1)], RUST[2])
        for x, y in ((141, y0 + 2), (153, y1 + 2)):
            put_px(plank, x, y, STEEL[5])
        _finish(s, plank)


def _rame(lit):
    """Rame de la ligne 0 : taguée par Lou ; allumée, des voyageurs attendent encore à l'intérieur."""
    img = _layer(160, 72)
    if lit:
        _halo(img, 80, 66, 79, 5.5, DAWN, 170)
    _shadow(img, 80, 66, 78, 4)
    s = _layer(160, 72)
    _rame_shell(s, lit)
    _rame_glass(s, 14, 20, 10, 16, lit)
    _rame_door(s, 26, lit, 0)
    _rame_door(s, 100, lit, 4)
    for x, w, rider in ((51, 20, 1), (74, 22, 0), (124, 16, None), (142, 13, None)):
        _rame_glass(s, x, 19, w, 18, lit, rider)
    _rame_wounds(s)
    _spray(s, TAG_LOU, (MAGENTA[3], MAGENTA[2], VIOLET[2], MAGENTA[4]), 5, ((56, 54, 4), (74, 54, 3), (91, 54, 5)))
    _spray(s, TAG_VIDE, (GREEN[2], GREEN[2], GREEN[1], GREEN[3]), 2, ((127, 54, 3), (149, 54, 2)))
    return _finish(img, s)


# ---------------------------------------------------------------- Tourniquet (2 x 32x48)

NO_ENTRY = ["o...o", ".o.o.", "..o..", ".o.o.", "o...o"]
GO = ["..o..", ".ooo.", "ooooo", "..o..", "..o.."]


def _tourniquet(opened):
    """Portillon de métro : caisson validateur, tripode de chrome ; ouvert, les bras retombent."""
    led = GREEN if opened else RED
    img = _layer(32, 48)
    _halo(img, 16, 44, 15.5, 3.4, led[:3], 170)
    _shadow(img, 11, 44, 11, 2.4)
    s = _layer(32, 48)
    arms = [((16, 24), (20, 38)), ((15, 25), (15, 39))] if opened else [((16, 24), (22, 37)), ((16, 22), (31, 22))]
    for a, b in arms:
        _path(s, [a, b], STEEL[1], 4)
        _path(s, [(a[0], a[1]), (b[0], b[1])], STEEL[3], 2)
        _path(s, [(a[0] - (a[1] != b[1]), a[1] - 1), (b[0] - (a[1] != b[1]), b[1] - 1)], STEEL[5])
    _finish(img, s)
    s = _layer(32, 48)
    _rows(s, 3, 9, 14, "5554", STEEL)
    _rows(s, 2, 13, 15, "44444443333333333222222222211111", STEEL)
    fill_rect(s, 14, 13, 3, 32, STEEL[2])
    fill_rect(s, 2, 13, 1, 30, STEEL[5])
    # écran du haut : croix ou flèche, lecteur de titres, fente à ticket
    fill_rect(s, 4, 14, 9, 9, INK)
    fill_rect(s, 5, 15, 7, 7, led[0])
    _grid(s, 6, 16, GO if opened else NO_ENTRY, {"o": led[3]})
    fill_rect(s, 5, 26, 7, 2, INK)
    fill_rect(s, 6, 26, 5, 1, GOLD[2])
    fill_ellipse(s, 8.5, 33, 3, 3, VIOLET[1])
    _grid(s, 7, 31, ["ooo", "o.o", "o.o", "ooo"], {"o": VIOLET[4]})
    for i in range(12):
        fill_rect(s, 2 + i, 41, 1, 3, GOLD[3] if i // 3 % 2 else NIGHT[0])
    fill_rect(s, 4, 10, 11, 1, led[2])
    fill_rect(s, 5, 10, 6, 1, led[3])
    _finish(img, s)
    hub = _layer(32, 48)
    for r, col in ((3.4, STEEL[1]), (2.6, STEEL[3]), (1.4, led[2])):
        fill_ellipse(hub, 16.5, 23, r, r, col)
    return _finish(img, hub)


# ---------------------------------------------------------------- Horloge de quai arrêtée à 06 h 12 (32x64)

def _horloge(_frame):
    """Horloge de quai sur pied : aiguilles et volets figés à 06 h 12, le verre fêlé par la Rémanence."""
    img = _layer(32, 64)
    _halo(img, 16, 59, 14, 3.4, VIOLET, 130)
    _shadow(img, 16, 59, 11, 2.4)
    s = _layer(32, 64)
    _drum(s, 16, 56, 9, 2.4, 4, STEEL[:4], [(1, STEEL[4]), (0.7, STEEL[3])], [(1, GOLD[:3])])
    _columns(s, 13, 24, 32, "154321", STEEL)
    for y in (39, 52):
        _rows(s, 12, y, 8, "432", GOLD)
    _path(s, [(14, 41), (14, 51)], STEEL[5])
    # caisson à volets
    _rows(s, 4, 27, 24, "4", STEEL)
    fill_rect(s, 4, 28, 24, 9, STEEL[1])
    fill_rect(s, 5, 28, 22, 8, NIGHT[0])
    _tiny(s, 7, 29, "06:12", GOLD[3])
    fill_rect(s, 5, 31, 22, 1, _alpha(NIGHT[0], 120))
    # cadran
    _annulus(s, 16, 13.5, 10, 12.4, _torus(STEEL, 0.6))
    fill_ellipse(s, 16, 13.5, 10.4, 10.4, STEEL[3])
    fill_ellipse(s, 16, 13.8, 10, 9.8, STEEL[5])
    fill_ellipse(s, 15, 12.5, 8, 7.8, WHITE)
    for i in range(12):
        a = i * math.tau / 12
        for r in (8.6, 7.4) if i % 3 == 0 else (8.6,):
            put_px(s, math.floor(16 + math.cos(a) * r), math.floor(13.5 + math.sin(a) * r), NIGHT[1])
    _path(s, [(15, 13), (15, 18)], NIGHT[1])
    _path(s, [(16, 13), (16, 18)], NIGHT[1])
    _path(s, [(16, 13), (23, 11)], NIGHT[1])
    _path(s, [(13, 15), (9, 18)], RED[2])  # trotteuse
    fill_rect(s, 15, 12, 2, 2, RED[2])
    _finish(img, s)
    crack = _layer(32, 64)
    _path(crack, [(9, 4), (12, 7), (10, 9), (13, 11)], NIGHT[0])
    img.alpha_composite(_fringed(crack, 1))
    return img


# ---------------------------------------------------------------- Tentes des naufragés du quai (2 x 64x48)

TENT = [ORANGE[0], lerp_color(ORANGE[0], ORANGE[1], 0.5), ORANGE[1], ORANGE[2], ORANGE[3]]
SLEEPER = ["...ooo......", "..ooooo.....", "..ooooo.....", "...ooo......", "..oooooo....", ".oooooooo...", ".oooooooooo.",
           ".ooooooooooo", ".ooooooooooo"]


def _dome(x):
    """Hauteur de la toile du dôme à l'abscisse x."""
    return round(42 - 34 * max(0.0, 1 - ((x + 0.5 - 32) / 28) ** 2) ** 0.62)


def _dome_tent(s):
    """Tente dôme orange, éclairée de l'intérieur : quelqu'un lit dedans."""
    for x in range(4, 60):
        for y in range(_dome(x), 43):
            seam = 11 + 5 * ((y - 8) / 34) ** 2
            panel = 3 if x < 32 - seam else 2 if x < 32 + seam else 1
            put_px(s, x, y, TENT[panel - (y > 36)])
    for x in range(5, 59):
        put_px(s, x, _dome(x), TENT[4] if x < 34 else TENT[3])
    for side in (-1, 1):  # arceaux
        pts = [(32 + side * (11 + 5 * k * k), 9 + 33 * k) for k in (0, 0.25, 0.5, 0.75, 1)]
        _path(s, pts, TENT[4] if side < 0 else TENT[3])
        _path(s, [(x + 1, y) for x, y in pts], TENT[0])
    # porte roulée sur le côté, lumière chaude, silhouette
    door = [(22, 43), (23, 30), (27, 22), (32, 19), (37, 22), (41, 30), (42, 43)]
    poly(s, door, GOLD[2])
    poly(s, [(25, 43), (26, 31), (32, 23), (38, 31), (39, 43)], GOLD[3])
    fill_ellipse(s, 35, 31, 3, 3, GOLD[4])
    _grid(s, 25, 34, SLEEPER, {"o": VIOLET[0]})
    _path(s, door[:4], TENT[4], 2)
    _path(s, door[3:], TENT[0])
    fill_rect(s, 11, 28, 6, 6, VIOLET[1])  # pièce cousue
    for k in range(0, 6, 2):
        put_px(s, 10, 28 + k, WHITE)
        put_px(s, 17, 29 + k, WHITE)


def _banner_shelter(s):
    """Abri couvert d'une affiche AUBE+ récupérée : on dort sous l'aube qu'on ne peut pas se payer."""
    fill_rect(s, 5, 20, 54, 23, NIGHT[0])
    _halo(s, 19, 35, 13, 8, DAWN, 255)
    for y, tone in ((36, 2), (37, 1), (41, 0)):  # cartons
        fill_rect(s, 8, y, 48, 7 if y == 37 else 2, RUST[tone])
    _path(s, [(24, 35), (36, 33), (52, 34)], VIOLET[1], 5)
    _path(s, [(23, 33), (36, 31), (52, 32)], VIOLET[3])
    fill_ellipse(s, 19, 33.5, 3.6, 3, GOLD[2])
    fill_ellipse(s, 18, 32, 4, 2.6, RUST[0])
    paper = [GOLD[1], lerp_color(GOLD[2], GOLD[3], 0.4), GOLD[3], GOLD[4]]
    for x in range(1, 63):  # affiche tendue, plus basse au milieu
        u = (x + 0.5 - 32) / 31
        top, low = 5 + max(0, round((abs(u) - 0.72) * 42)), round(26 - 4 * u * u)
        for y in range(top, low):
            fold = math.sin(x * 0.55 + y * 0.09)
            put_px(s, x, y, paper[3 if y == top else 0 if y == low - 1 else 1 if fold > 0.8 else 2])
    _helia(s, 32, 14, 6, [GOLD[1], GOLD[1], ORANGE[2], ORANGE[2], ORANGE[1]], 2)
    fill_rect(s, 18, 14, 28, 1, ORANGE[1])
    _text(s, 16, 16, "AUBE+", RUST[1])
    fill_rect(s, 47, 8, 7, 5, STEEL[3])  # adhésif
    _rows(s, 47, 8, 7, "4", STEEL)


def _tente(kind):
    """0 tente dôme habitée ; 1 abri sous affiche."""
    img = _layer(64, 48)
    _halo(img, 32 - 14 * kind, 43, 26 - 8 * kind, 4.4, DAWN, 200)
    _shadow(img, 32, 43, 31, 3.2)
    s = _layer(64, 48)
    (_dome_tent, _banner_shelter)[kind](s)
    _finish(img, s)
    front = _layer(64, 48)
    if kind == 0:  # chaussures devant la porte
        for x in (45, 49):
            fill_rect(front, x, 42, 3, 3, NIGHT[3])
            fill_rect(front, x, 44, 4, 1, WHITE)
    else:  # poteaux, lanterne, cabas
        for x in (4, 57):
            _columns(front, x, 22, 22, "431", STEEL)
        _columns(front, 10, 36, 8, "2321", STEEL)
        fill_rect(front, 10, 38, 4, 4, GOLD[4])
        fill_rect(front, 46, 36, 9, 8, MAGENTA[1])
        _rows(front, 46, 36, 9, "2", MAGENTA)
        _path(front, [(48, 35), (49, 33), (52, 33), (53, 35)], MAGENTA[2])
    return _finish(img, front)


# ---------------------------------------------------------------- Générateur (2 x 48x48)

BOLT = ["....oo", "...oo.", "..oo..", ".ooooo", "...oo.", "..oo..", ".oo...", ".o...."]


def _generateur_body(s):
    """Isolateurs de porcelaine, capot orange, bande de sécurité."""
    body = [RUST[0], ORANGE[0], lerp_color(ORANGE[0], ORANGE[1], 0.6), ORANGE[2], GOLD[3]]
    for x in (11, 33):
        _columns(s, x - 1, 3, 12, "431", STEEL)
        for y in (4, 7, 10):
            _columns(s, x - 4, y, 2, "455443221", STEEL)
        _rows(s, x - 1, 1, 3, "42", GOLD)
    _rows(s, 3, 14, 38, "4433", body)
    _rows(s, 2, 18, 40, "333333333322222222222", body)
    fill_rect(s, 39, 18, 3, 21, body[1])
    fill_rect(s, 2, 18, 1, 20, body[4])
    for i in range(40):
        fill_rect(s, 2 + i, 39, 1, 4, GOLD[3] if (i + 1) // 4 % 2 else NIGHT[0])
    fill_rect(s, 2, 39, 40, 1, STEEL[2])


def _generateur_front(s, lit):
    """Ventilateur à gauche ; tableau à droite : éclair, jauge, fente d'aération."""
    for r, col in ((9, ORANGE[0]), (8, STEEL[3]), (7, CYAN[0] if lit else NIGHT[0])):
        fill_ellipse(s, 14, 28.5, r, r, col)
    for i in range(6):
        a = i * math.tau / 6 + 0.3
        tip = (13.5 + math.cos(a) * 6, 28 + math.sin(a) * 6)
        _path(s, [(13.5, 28), tip], CYAN[2] if lit else STEEL[1], 1 if lit else 2)
    fill_ellipse(s, 14, 28.5, 2, 2, STEEL[4])
    fill_rect(s, 25, 20, 13, 12, INK)
    fill_rect(s, 26, 21, 11, 10, NIGHT[1])
    _grid(s, 27, 22, BOLT, {"o": GOLD[3] if lit else GOLD[1]})
    fill_rect(s, 34, 22, 2, 8, NIGHT[0])
    for i in range(4):
        fill_rect(s, 34, 28 - i * 2, 2, 1, GREEN[2] if lit else RED[1] if i == 0 else NIGHT[2])
    fill_rect(s, 25, 34, 13, 3, STEEL[1])
    fill_rect(s, 26, 35, 11, 1, INK)


def _generateur(lit):
    """Groupe électrogène du quai : levier baissé ; levé, l'arc saute entre les isolateurs."""
    img = _layer(48, 48)
    if lit:
        _halo(img, 24, 43, 23.5, 4, CYAN, 220)
    _shadow(img, 24, 43, 22, 3)
    s = _layer(48, 48)
    _generateur_body(s)
    _generateur_front(s, lit)
    _finish(img, s)
    lever = _layer(48, 48)
    end = (44, 15) if lit else (44, 37)
    _path(lever, [(41, 26), end], STEEL[4], 2)
    fill_ellipse(lever, 41.5, 26.5, 2.5, 2.5, STEEL[2])
    fill_ellipse(lever, end[0] + 0.5, end[1], 2.4, 2.4, GREEN[2] if lit else RED[2])
    _finish(img, lever)
    if lit:
        arc = _layer(48, 48)
        _path(arc, [(11, 2), (15, 5), (18, 2), (22, 7), (26, 3), (29, 5), (33, 2)], WHITE)
        _path(arc, [(18, 3), (21, 10), (24, 8), (28, 11)], CYAN[3])
        _aura(arc, CYAN, (200, 130, 80))
        img.alpha_composite(arc)
        _spill(img, 24, 6, 16, CYAN[3], 0.4)
    return img


# ---------------------------------------------------------------- Lit d'hôpital (2 x 64x48)

TEAL = [GREEN[0], lerp_color(GREEN[0], CYAN[1], 0.45), lerp_color(GREEN[1], CYAN[1], 0.5), lerp_color(GREEN[2], CYAN[2], 0.5),
        lerp_color(GREEN[3], CYAN[3], 0.5)]
CASTER = [".oo.", "oOOo", "oOOo", ".oo."]


def _lit_frame(s):
    """Cadre d'acier : chevets, tranche du matelas, piètement à roulettes."""
    for x, y, h in ((2, 9, 32), (58, 16, 25)):
        _columns(s, x, y, h, "5431", STEEL)
        _rows(s, x, y, 4, "5", STEEL)
    _rows(s, 6, 33, 52, "4332", STEEL)
    _rows(s, 5, 37, 54, "421", STEEL)
    for x in (9, 50):
        _columns(s, x + 1, 40, 2, "31", STEEL)
        _grid(s, x, 41, CASTER, {"o": NIGHT[1], "O": STEEL[2]})
    _path(s, [(14, 41), (49, 41)], STEEL[1])


def _lit_linen(s, hump):
    """Drap, oreiller adossé au chevet, couverture turquoise à revers blanc ; hump = relief des jambes."""
    _rows(s, 6, 17, 52, "5555444433333333", STEEL)
    for x in range(26, 58):
        rise = round(hump * math.sin(max(0.0, 1 - ((x - 40) / 17) ** 2) * math.pi / 2))
        for y in range(17 - rise, 36):
            lane = (x * 0.8 + (y - 17) * 1.1) % 17  # trois grands plis obliques
            tone = 3 if lane < 3 else 1 if lane > 14 else 2
            put_px(s, x, y, TEAL[4 if y == 17 - rise else max(0, tone - (y > 32))])
    for y in range(16, 37):
        _rows(s, 21, y, 6, "5" if y < 33 else "4", STEEL)
        put_px(s, 21, y, WHITE)
        put_px(s, 26, y, STEEL[3])
    for x, y, w, h, tone in ((7, 14, 13, 18, 3), (7, 13, 12, 17, 4), (7, 13, 10, 13, 5)):
        fill_rect(s, x, y, w, h, STEEL[tone])
    fill_rect(s, 8, 12, 9, 1, WHITE)
    _path(s, [(10, 20), (14, 22), (15, 25)], STEEL[3])


def _lit_rail(img):
    """Barrière latérale relevée et fiche du patient accrochée au pied."""
    s = _layer(64, 48)
    for x in (24, 36, 48):
        fill_rect(s, x, 28, 1, 9, STEEL[3])
    for y in (28, 32):
        _rows(s, 23, y, 28, "53", STEEL)
    fill_rect(s, 53, 27, 7, 10, STEEL[5])
    _rows(s, 53, 27, 7, "2", STEEL)
    fill_rect(s, 55, 26, 3, 2, GOLD[2])
    for y, w in ((30, 5), (32, 3), (34, 4)):
        fill_rect(s, 54, y, w, 1, STEEL[2])
    _finish(img, s)


# Assise de profil, la tête penchée : h et H cheveux, f visage, e paupière, b corps, a bras, d ce qui s'efface.
SLEEPLESS = [".....HHHHh...............", "...hHHHHHHhh.............", "..hHHHhhHHHhh............", ".hhHHhhhhhHff............",
             ".hHHhhhhhffff............", ".hHhhhhhfffff............", ".hHhhhhhfffeef...........", ".hhhhhhffffffff..........",
             ".hhhhhhhffffff...........", "..hhhhhhfffff............", "..hHhhhh.fff.............", ".hHHhhbbbbb..............",
             ".hHhhbbbbbbbb............", ".hhhbbbbbbbbbb...........", ".hhhbbbbbaabbb...........", "..hbbbbbbaaabbb..........",
             "..hdbbbbbbaaabbbb........", "...ddbbbbbbaaaaaabb......", "...dddbbbbbbaaaaaaaff....", "...dddddbbbbbbbbaaafff...",
             "...dddddddddbbbbbbbb....."]
LIGHT = {"h": CYAN[2], "H": CYAN[3], "f": WHITE, "e": CYAN[1], "b": CYAN[4], "a": WHITE, "d": VIOLET[3]}


def _lit(occupied):
    """Lit d'hôpital : vide, ou quelqu'un de lumière y attend, assis."""
    img = _layer(64, 48)
    if occupied:
        _halo(img, 32, 42, 31.5, 5.5, CYAN, 170)
    _shadow(img, 32, 43, 30, 3)
    s = _layer(64, 48)
    _lit_frame(s)
    _lit_linen(s, 4 if occupied else 0)
    _finish(img, s)
    if occupied:
        _spill(img, 20, 18, 34, CYAN[1], 0.6)
        ghost = _layer(64, 48)
        _grid(ghost, 8, 2, SLEEPLESS, LIGHT)
        ghost = _fringed(ghost, 1)
        _aura(ghost, CYAN, (170, 120, 80))
        img.alpha_composite(ghost)
    _lit_rail(img)
    if occupied:
        for i in range(8):
            x, y = 24 + hash2d(i, 5, 31) % 32, 1 + hash2d(i, 6, 31) % 12
            put_px(img, x, y, GOLD[4 if i % 3 else 2])
    return img


# ---------------------------------------------------------------- Perfusion et électrocardiogramme (4 x 32x48)

PULSE = [0, 0, 0, -1, -1, 0, 1, -2, -5, -1, 3, 1, 0, 0, -1, 0]  # un battement, en pixels


def _moniteur_stand(s):
    """Potence, chariot à roulettes, caisse du moniteur et ses trois voyants."""
    _columns(s, 5, 4, 39, "42", STEEL)
    _rows(s, 2, 3, 9, "4", STEEL)
    for x, y in ((2, 4), (10, 4)):
        put_px(s, x, y, STEEL[3])
    _rows(s, 1, 43, 10, "42", STEEL)
    _rows(s, 13, 31, 16, "543", STEEL)
    for x, col in ((14, "42"), (26, "31")):
        _columns(s, x, 33, 10, col, STEEL)
    _rows(s, 13, 37, 16, "4322", STEEL)
    fill_rect(s, 19, 38, 4, 1, INK)
    for x in (13, 26):
        fill_rect(s, x, 43, 3, 2, NIGHT[2])
    _rows(s, 11, 14, 20, "55444433333332222", STEEL)
    for i, col in enumerate((GREEN[2], GOLD[2], RED[2])):
        fill_rect(s, 13 + i * 3, 29, 2, 1, col)


def _moniteur_trace(s, frame):
    """Écran vert : le battement défile d'un quart d'écran par image, vif en tête et pâlissant derrière."""
    fill_rect(s, 12, 16, 18, 12, INK)
    fill_rect(s, 13, 17, 16, 10, GREEN[0])
    fill_rect(s, 13, 22, 16, 1, lerp_color(GREEN[0], GREEN[1], 0.4))
    last = 22 + PULSE[-frame * 4 % 16]
    for i in range(16):
        y = 22 + PULSE[(i - frame * 4) % 16]
        age = (frame * 4 + 12 - i) % 16
        _path(s, [(13 + i, last), (13 + i, y)], GREEN[3] if age < 5 else GREEN[2] if age < 12 else GREEN[1])
        last = y


def _moniteur(frame):
    """Potence à perfusion et moniteur cardiaque : la goutte tombe, le tracé défile."""
    img = _layer(32, 48)
    _halo(img, 19, 44, 13, 3, GREEN[:3], 130)
    _shadow(img, 17, 44, 14, 2.4)
    s = _layer(32, 48)
    _moniteur_stand(s)
    _moniteur_trace(s, frame)
    _finish(img, s)
    bag = _layer(32, 48)
    fill_rect(bag, 7, 5, 7, 9, CYAN[4])
    fill_rect(bag, 7, 8, 7, 6, CYAN[2])
    fill_rect(bag, 7, 8, 7, 1, CYAN[3])
    fill_rect(bag, 8, 9, 1, 4, CYAN[4])
    fill_rect(bag, 9, 14, 3, 2, STEEL[4])
    _finish(img, bag)
    tube = _layer(32, 48)
    _path(tube, [(10, 16), (10, 27), (8, 34), (10, 40), (16, 41)], CYAN[1])
    img.alpha_composite(tube)
    put_px(img, 10, 17 + frame * 3, WHITE)
    put_px(img, 10, 18 + frame * 3, CYAN[3])
    return img


# ---------------------------------------------------------------- Armoire à dossiers (2 x 32x48)

def _drawer(s, y, h):
    """Façade de tiroir : porte-étiquette et poignée."""
    fill_rect(s, 4, y, 24, h, STEEL[3])
    fill_rect(s, 4, y, 24, 1, STEEL[4])
    fill_rect(s, 4, y, 1, h, STEEL[4])
    fill_rect(s, 4, y + h - 1, 24, 1, STEEL[1])
    fill_rect(s, 26, y + 1, 2, h - 1, STEEL[2])
    fill_rect(s, 7, y + 2, 6, 3, STEEL[5])
    fill_rect(s, 8, y + 3, 4, 1, STEEL[1])
    _rows(s, 16, y + 3, 7, "51", STEEL)


def _archive(opened):
    """Archives médicales : fermée, ou un tiroir tiré sur les dossiers et une fiche qui luit."""
    img = _layer(32, 48)
    _shadow(img, 16, 44, 14.5, 2.6)
    s = _layer(32, 48)
    _rows(s, 3, 4, 26, "55444", STEEL)
    fill_rect(s, 3, 9, 26, 35, STEEL[2])
    fill_rect(s, 3, 9, 1, 35, STEEL[4])
    fill_rect(s, 28, 9, 1, 35, STEEL[1])
    for i in range(4):
        _drawer(s, 10 + i * 8, 7)
    _rows(s, 3, 42, 26, "10", STEEL)
    fill_rect(s, 25, 12, 2, 2, GREEN[2] if opened else RED[2])
    _finish(img, s)
    if not opened:
        return img
    tray = _layer(32, 48)
    fill_rect(tray, 3, 18, 26, 12, NIGHT[0])
    for i, (x, col) in enumerate(((5, RUST[2]), (9, STEEL[4]), (13, RUST[3]), (22, STEEL[4]), (25, RUST[2]))):
        y = 16 + i % 2
        fill_rect(tray, x, y, 3, 13, col)
        fill_rect(tray, x, y, 3, 1, WHITE)
        fill_rect(tray, x + 2, y + 1, 1, 12, lerp_color(col, NIGHT[1], 0.45))
    fill_rect(tray, 17, 9, 4, 19, CYAN[3])
    fill_rect(tray, 17, 9, 1, 19, WHITE)
    fill_rect(tray, 18, 11, 2, 1, CYAN[1])
    fill_rect(tray, 18, 13, 3, 1, CYAN[1])
    _drawer(tray, 27, 9)
    fill_rect(tray, 3, 27, 1, 9, STEEL[4])
    _finish(img, tray)
    glow = _layer(32, 48)
    fill_rect(glow, 17, 9, 4, 8, CYAN[4])
    _aura(glow, CYAN, (190, 130, 80))
    glow.paste((0, 0, 0, 0), (17, 9, 21, 17))
    img.alpha_composite(glow.crop((0, 0, 32, 27)))
    return img


# ---------------------------------------------------------------- Accueil et son hologramme d'AUBE (96x56)

ACCUEIL = [".ooo...ooo...ooo..o...o..ooooo..ooo..o....", "o...o.o...o.o...o.o...o..o.......o...o....",
           "o...o.o.....o.....o...o..o.......o...o....", "ooooo.o.....o.....o...o..oooo....o...o....",
           "o...o.o.....o.....o...o..o.......o...o....", "o...o.o...o.o...o.o...o..o.......o...o....",
           "o...o..ooo...ooo...ooo...ooooo..ooo..ooooo"]
AUBE_BUST = ["........hhhhhhh.......", "......hhHHHHHHhhh.....", "....hhHHHHHHHHHhhh....", "...hHHHHhHHHHHHhhhh...",
             "..hHHHHhHHHHhHHHhhhk..", "..hHHHhHHHHhffHHHhhk..", ".hHHHhHHHhhffffHHhhk..", ".hHHhHHHhfffffffHhhk..",
             ".hHHhHHhffffffffHhhk..", ".hHhhHhffffffffffhhk..", ".hHhhhfbbbffffbbbshk..", ".hHhhhffffffffffsshk..",
             ".hhhhfbbbbffbbbbfshk..", ".khhhffgGfffgGffsshk..", "hhkhhffffffffffssshk..", "Hhhkhsffffffsffsshk...",
             "hHHhksffffffffsskk....", "HhHHhkfbffffbffskk....", "hHhHhkffbbbbffskk.....", "HhHhh.ksffffssk.......",
             "hHhHh..kssssshh.......", ".hHhh..fffffshh.......", "..hh.wwfffffsww.......", "..hwwwwwfffswwwwww....",
             ".wwwwwwwwffwwwwwwwww..", "wwwwwwwwwwwwwwwwwwwww."]
AUBE_TONES = {"k": CYAN[0], "h": CYAN[1], "H": CYAN[2], "f": CYAN[4], "s": CYAN[3], "b": CYAN[0], "g": GOLD[2], "G": GOLD[4],
              "w": CYAN[2]}


def _accueil_desk(s):
    """Banque ronde d'émail blanc, liseré turquoise, enseigne."""
    _drum(s, 48, 34, 45, 7.4, 12, STEEL[2:], [(1, STEEL[5]), (0.95, STEEL[4])], [(0, [WHITE] * 2), (10, TEAL), (11, TEAL[:4])])
    fill_ellipse(s, 48, 32.5, 34, 4.4, STEEL[1])
    fill_ellipse(s, 48, 33.5, 33, 3.8, NIGHT[1])
    fill_ellipse(s, 48, 34.6, 14, 2.2, STEEL[1])
    fill_ellipse(s, 48, 34.2, 12.5, 1.8, CYAN[2])
    fill_ellipse(s, 48, 34.2, 8, 1, CYAN[4])
    _grid(s, 27, 43, ACCUEIL, {"o": TEAL[0]})


def _accueil_things(s):
    """Sur la banque : écran de dos, plante, sonnette."""
    _rows(s, 10, 17, 17, "5444433322", STEEL)
    _helia(s, 18, 24, 3, GOLD, 0)
    fill_rect(s, 14, 24, 9, 1, GOLD[2])
    _rows(s, 16, 27, 5, "2222", STEEL)
    fill_rect(s, 13, 31, 11, 2, STEEL[3])
    _rows(s, 75, 27, 8, "33221", RUST)
    for i, (dx, dy) in enumerate(((-7, -6), (-5, -10), (-1, -12), (4, -11), (7, -6), (2, -7), (-3, -6))):
        _path(s, [(79, 27), (79 + dx * 0.6, 27 + dy * 0.8), (79 + dx, 27 + dy)], GREEN[1 + i % 2], 2)
    fill_rect(s, 64, 36, 5, 2, GOLD[2])
    _rows(s, 65, 34, 3, "43", GOLD)


def _accueil(frame):
    """Banque d'accueil ronde ; l'hologramme d'AUBE y sourit à tout le monde ; image 1, plus personne."""
    img = _layer(96, 56)
    _halo(img, 48, 50, 47.5, 5.4, CYAN, 170)
    _shadow(img, 48, 50, 45, 4.6)
    s = _layer(96, 56)
    _accueil_desk(s)
    _finish(img, s)
    s = _layer(96, 56)
    _accueil_things(s)
    _finish(img, s)
    if frame == 1:
        return img
    poly(img, [(42, 34), (54, 34), (60, 24), (36, 24)], _alpha(CYAN[2], 70))
    holo = _layer(96, 56)
    _grid(holo, 38, 3, AUBE_BUST, AUBE_TONES)
    _scanned(holo, 1)
    _aura(holo, CYAN, (150, 100, 60))
    img.alpha_composite(holo)
    return img


# ---------------------------------------------------------------- Vitrail de la Nef (4 x 64x96)

NAVE_STONE = [NIGHT[1], NIGHT[2], NIGHT[3], lerp_color(NIGHT[4], VIOLET[3], 0.2), lerp_color(STEEL[3], VIOLET[3], 0.3),
              lerp_color(STEEL[4], VIOLET[4], 0.3)]


def _lancet(cx, spring, w, r, low):
    """Contour d'une ogive : naissance de l'arc à la hauteur spring, demi-largeur w, rayon r, pied à low."""
    end = math.acos((r - w) / r)
    left = [(cx - w + r - r * math.cos(end * k / 12), spring - r * math.sin(end * k / 12)) for k in range(13)]
    return [(cx - w, low)] + left + [(2 * cx - x, y) for x, y in reversed(left)] + [(cx + w, low)]


def _glass(x, y, frame):
    """Morceau de verre sous le pixel : (identifiant, rampe, clarté 0 à 1)."""
    dx, dy = x + 0.5 - 32, y + 0.5 - 42
    r, turn = math.hypot(dx, dy), math.atan2(dy, dx) / math.tau * 16 + 16
    k = int(turn + 0.5) % 16
    if r < 12.5:
        return "face", GOLD, 1
    if y >= 66:
        crest = 66 + 1.6 * math.sin(x * 0.35)
        band = max(0, int((y - crest) // 7))
        if abs(dx) < 11 - band * 2:
            cell = dx > (3 if band % 2 else -3)
            return ("reflet", band, cell), GOLD[1:], 0.3 + 0.4 * ((cell + band + frame) % 4 == 0)
        cell = int((x + (band % 2) * 6 + 24) // 12)
        return ("mer", band, cell), CYAN[:4], 0.3 + 0.35 * ((cell * 3 + band * 5 + frame) % 4 == 0)
    if r < 16:
        return ("halo", k), CORAL + [ORANGE[3]], 0.55 + 0.4 * ((k + frame) % 4 == 0)
    reach = 40 if k % 2 == 0 else 29
    if abs((turn + 0.5) % 1 - 0.5) < 0.52 * (1 - (r - 16) / (reach - 16)):
        return ("rayon", k), (GOLD if k % 2 == 0 else ORANGE), 0.55 + 0.35 * ((k // 2 + frame) % 4 == 0)
    gap, far = int(turn) % 16, r > 27
    return ("ciel", gap, far), (VIOLET if far else MAGENTA)[:4], 0.3 + 0.25 * (hash2d(gap, far, 4) % 3 == 0)


FACE_GLASS = ["........mmmmmmm........", ".....mmmLLLLLLmmm......", "....mLLLLLLLLmmmmm.....", "...mLLLLLLLLLmmmmmm....",
              "..mLLLLLLLLLLmmmmmmm...", "..LLLLLLLLLLLmmmmmmm...", ".mLLbbbbLLLLLmbbbbmmm..", ".LLbLLLLbLLLmbmmmmbmm..",
              ".LLLLLLLLLLLmmmmmmmmm..", ".LLLLLLLLLLLmmmmmmmmm..", ".LLbLLLbLLLLmmbmmmbmm..", ".LLLbbbLLLLLmmmbbbmmm..",
              ".LLLLbLLLLLLmmmmbmmmd..", ".LLLLLLLLLLLmmmmmmmmd..", ".mLLcLLLLLLbbmmmmcmdd..", "..LLccLLLLLLmmmmccmd...",
              "..mLLLLLbLLLmmbmmmdd...", "...mLLLLrbbbbbrmmdd....", "....mLLLLrRRRrmmdd.....", ".....mmLLLrrrmmdd......",
              "......mmmLLmmddd.......", ".........mmmdd........."]
FACE_TONES = {"L": GOLD[4], "m": GOLD[3], "d": GOLD[2], "b": GOLD[0], "r": RED[1], "R": RED[3], "c": CORAL[2]}


def _stone_arch(s, cx, spring, w, r, low, thick):
    """Cadre de pierre en ogive : claveaux, biseau éclairé à gauche, joint de néon corail côté verre."""
    poly(s, _lancet(cx, spring, w, r, low), WHITE)
    depth = _depth(s)
    for y in range(s.height):
        for x in range(s.width):
            d, left = depth[y, x], x < cx
            if not 0 < d <= thick:
                s.putpixel((x, y), (0, 0, 0, 0))
                continue
            # angle vu du centre de l'arc opposé : les joints des claveaux y convergent
            a = math.atan2(max(0, spring - y), abs(x - cx) - w + r)
            joint = (a * 6.5) % 1 < 0.11 if y < spring else (y - spring) % 9 == 0
            tone = (4 if d < 3 else 3) if left else (2 if d < 3 else 3)
            s.putpixel((x, y), CORAL[2] if d == thick else NAVE_STONE[max(0, tone - 2 * joint)])


def _vitrail(frame):
    """Vitrail à LED : le visage paisible d'une aube au-dessus de la mer, rayons qui s'allument tour à tour."""
    img = _layer(64, 96)
    s = _layer(64, 96)
    _stone_arch(s, 31.5, 50, 28, 54, 91, 5)
    glass = _layer(64, 96)
    poly(glass, _lancet(32, 50, 23, 49, 87), WHITE)
    for y in range(96):
        for x in range(64):
            if glass.getpixel((x, y))[3]:
                piece, tones, v = _glass(x, y, frame)
                right, below, before, above = (_glass(x + ox, y + oy, frame)[0] != piece
                                               for ox, oy in ((1, 0), (0, 1), (-1, 0), (0, -1)))
                s.putpixel((x, y), INK if right or below else _pick(tones, v + 0.22 * (before or above)))
    _grid(s, 21, 31, FACE_GLASS, FACE_TONES)
    _rows(s, 1, 88, 62, "54321", NAVE_STONE)
    return _finish(img, s)


# ---------------------------------------------------------------- Autel-serveur, au sommet de la Nef (4 x 96x96)

LEDS = [CYAN[2], CYAN[3], VIOLET[3], MAGENTA[2], CYAN[1], NIGHT[2], VIOLET[1]]


def _leds(s, x, y, w, h, frame, seed):
    """Façade de serveurs : lames sombres, diodes qui clignotent chacune à son rythme."""
    fill_rect(s, x, y, w, h, NIGHT[0])
    for j in range(0, h - 1, 3):
        fill_rect(s, x, y + j, w, 1, NIGHT[2])
        for i in range(1, w - 1, 2):
            n = hash2d(x + i, y + j, seed)
            if n % 5:
                put_px(s, x + i, y + j + 1, LEDS[(n // 7) % 7] if (n // 3 + frame) % 4 else NIGHT[1])


def _autel_tower(s, x, frame, tones):
    """Tourelle : baie de serveurs coiffée d'un gâble et d'une antenne."""
    _columns(s, x, 31, 28, tones, NAVE_STONE)
    _leds(s, x + 3, 34, 10, 23, frame, x)
    poly(s, [(x - 1, 31), (x + 7.5, 14), (x + 16, 31)], NAVE_STONE[int(tones[1])])
    _path(s, [(x - 1, 31), (x + 7, 14)], NAVE_STONE[5])
    fill_ellipse(s, x + 8, 25, 3, 3, INK)
    fill_ellipse(s, x + 8, 25, 2, 2, MAGENTA[2])
    _columns(s, x + 7, 8, 7, "53", NAVE_STONE)
    fill_rect(s, x + 7, 7, 2, 2, CYAN[3] if (frame + x) % 2 else CYAN[1])


def _autel_pipes(s, side):
    """Tuyaux d'orgue étagés sur leur buffet, bouche sombre au pied."""
    for i, top in enumerate((43, 36, 30)):
        x = 47.5 + side * (42.5 - i * 5)
        for k, tone in enumerate("5432"):
            fill_rect(s, int(x - 1.5) + k, top, 1, 62 - top, STEEL[int(tone)])
        fill_rect(s, int(x - 1.5), top, 4, 1, STEEL[1])
        fill_rect(s, int(x - 0.5), 55, 2, 3, INK)
    x = 3 if side < 0 else 77
    _rows(s, x, 62, 16, "543222222222222222211", NAVE_STONE)
    _leds(s, x + 2, 66, 12, 13, 0, 9)


def _autel_niche(s, frame):
    """Grande ogive ouverte sur une nuit rayonnante, fleuron à antenne."""
    night = _layer(*s.size)
    poly(night, _lancet(48, 36, 14, 28, 58), WHITE)
    rays = _layer(*s.size)
    fill_rect(rays, 30, 8, 36, 51, NIGHT[0])
    for i in range(16):
        a = i * math.tau / 16 + 0.2
        _path(rays, [(47.5 + math.cos(a) * r, 36 + math.sin(a) * r) for r in (12, 40)], VIOLET[1 + (i + frame) % 2],
              1 + 2 * ((i + frame) % 2))
    s.paste(rays, (0, 0), night.getchannel("A"))
    arch = _layer(*s.size)
    _stone_arch(arch, 47.5, 36, 17, 31, 59, 4)
    s.alpha_composite(arch)
    _columns(s, 46, 5, 5, "532", NAVE_STONE)
    fill_rect(s, 45, 2, 5, 4, GOLD[2])
    fill_rect(s, 46, 1, 3, 5, GOLD[3])
    put_px(s, 46, 2, WHITE)


def _autel_relic(img, frame):
    """Ostensoir : pied d'or, soleil de rayons ; dans la lunette, une aube se lève sur la mer."""
    s = _layer(96, 96)
    for i in range(20):
        a = (i + 0.5) * math.tau / 20
        reach = 18.5 if i % 2 else 15.5
        _path(s, [(47.5 + math.cos(a) * r, 35.5 + math.sin(a) * r) for r in (12, reach)], GOLD[3 if a > math.pi else 2])
    for y, half, tone in ((49, 2, 3), (50, 1, 2), (51, 1, 2), (52, 2, 3), (53, 1, 2), (54, 1, 2), (55, 3, 3), (56, 5, 2), (57, 7, 1)):
        fill_rect(s, 48 - half, y, half, 1, GOLD[min(4, tone + 1)])
        fill_rect(s, 48, y, half, 1, GOLD[tone])
    _annulus(s, 47.8, 36, 9.8, 12.4, _torus(GOLD, 0.55))
    _finish(img, s)
    for r, col in ((9.8, VIOLET[1]), (8.4, MAGENTA[1]), (6.8, CORAL[1])):
        fill_ellipse(img, 47.8, 36, r, r, col)
    fill_ellipse(img, 48, 38, 4.6, 4.6, GOLD[4])
    for y in range(38, 46):
        for x in range(38, 58):
            if math.hypot(x + 0.5 - 47.8, y + 0.5 - 36) <= 9.8:
                glint = abs(x + 0.5 - 48) < 5 - (y - 38) * 0.6 and (x + y * 2 + frame) % 4 < 2
                put_px(img, x, y, GOLD[4] if glint else CYAN[1 if y < 41 else 0])


def _autel_heart(s, frame):
    """Châsse sous la dalle de verre : le Cœur d'Inès y bat, et tout le réseau avec lui."""
    fill_rect(s, 36, 57, 24, 3, CYAN[3])
    fill_rect(s, 36, 57, 24, 1, WHITE)
    fill_rect(s, 36, 61, 24, 21, GOLD[1])
    _rows(s, 36, 61, 24, "3", GOLD)
    fill_rect(s, 36, 61, 1, 21, GOLD[3])
    fill_rect(s, 37, 62, 22, 19, INK)
    if frame < 4:  # image 4 : la châsse est vide
        beat = (0, 1, 2, 1)[frame]
        for r, col in ((9.4, VIOLET[0]), (7.2 + beat * 0.7, MAGENTA[0])):
            fill_ellipse(s, 48, 71.5, r * 1.1, r, col)
        core = _layer(96, 96)
        _prism(core, 48, 71.5, 4.5, 15, frame / 4)
        _aura(core, [MAGENTA[1], MAGENTA[2], MAGENTA[4]], ((225, 130, 50), (235, 165, 80), (245, 205, 120), (235, 165, 80))[frame])
        s.alpha_composite(core.crop((37, 62, 59, 81)), (37, 62))  # la lueur reste derrière la vitre
    for x, y, h in ((38, 63, 9), (39, 63, 5), (57, 72, 8)):
        fill_rect(s, x, y, 1, h, CYAN[4])


def _autel_candles(img, frame):
    """Quatre petits cierges à diode ; chaque flamme vacille à son tour."""
    wax, fire = _layer(96, 96), _layer(96, 96)
    for i, (x, h) in enumerate(((23, 6), (28, 9), (66, 9), (71, 6))):
        _columns(wax, x, 58 - h, h, "53", STEEL)
        fill_rect(wax, x - 1, 58, 4, 1, GOLD[2])
        top = 53 - h
        _columns(fire, x, top + 1, 3, "43", GOLD)
        put_px(fire, x, top + 3, WHITE)
        put_px(fire, x + (i + frame) % 2, top, ORANGE[2])
    _finish(img, wax)
    _aura(fire, DAWN, (200, 110))
    img.alpha_composite(fire)


def _autel_table(s, frame):
    """Table de pierre : la châsse au centre, entre deux arcades d'égaliseurs où chante le chœur."""
    _rows(s, 20, 57, 56, "55542", NAVE_STONE)
    fill_rect(s, 20, 60, 56, 1, GOLD[2])
    fill_rect(s, 23, 62, 50, 20, NAVE_STONE[2])
    _rows(s, 23, 62, 50, "0", NAVE_STONE)
    for cx in (29.5, 65.5):
        poly(s, _lancet(cx, 70, 5, 7, 80), NAVE_STONE[4])
        poly(s, _lancet(cx, 70, 4, 6, 80), INK)
        for k in range(4):
            n = 3 + hash2d(int(cx), k, 40 + frame) % 10
            for j in range(0, n, 2):
                put_px(s, int(cx) - 3 + k * 2, 79 - j, CYAN[3] if j > n - 3 else VIOLET[2])
    _autel_heart(s, frame)


def _autel_steps(s, frame):
    """Deux marches de pierre, nez de lumière, tapis de fibres où l'impulsion descend."""
    for x, y, w in ((12, 81, 72), (3, 87, 90)):
        _rows(s, x, y, w, "443221", NAVE_STONE)
        fill_rect(s, x, y + 3, w, 1, CYAN[1])
    for y in range(81, 94):
        for x in range(39, 57):
            beat = (y * 2 + hash2d(x, 0, 12) + frame * 6) % 24 < 5
            put_px(s, x, y, (WHITE if beat else CYAN[2]) if x % 3 == 0 else CYAN[0] if x % 3 == 1 else CYAN[1])


def _autel(frame):
    """Autel-serveur : l'aube dans l'ostensoir, le Cœur d'Inès dessous, entre deux tourelles de serveurs et des orgues."""
    img = _layer(96, 96)
    _halo(img, 48, 91, 47.5, 4.8, CYAN, 190)
    s = _layer(96, 96)
    for side in (-1, 1):
        _autel_pipes(s, side)
    _finish(img, s)
    s = _layer(96, 96)
    _autel_tower(s, 16, frame, "5443333333332221")
    _autel_tower(s, 64, frame, "4333222222222110")
    _finish(img, s)
    s = _layer(96, 96)
    _autel_niche(s, frame)
    _finish(img, s)
    s = _layer(96, 96)
    _autel_steps(s, frame)
    _autel_table(s, frame)
    _finish(img, s)
    _autel_candles(img, frame)
    _autel_relic(img, frame)
    return img


# ---------------------------------------------------------------- Cierge-relais (2 x 32x48)

FLAME = ["....o....", "....o....", "...oo....", "...ooo...", "..ooyo...", "..oyyoo..", ".ooyyyo..", ".oyywyoo.", ".oywwyyo.",
         ".oywwwyo.", "..oywyo..", "...ooo..."]


def _cierge(lit):
    """Grand cierge-relais : tube à diode sur pied de fer ; allumé, une flamme de lumière et l'anneau du réseau."""
    img = _layer(32, 48)
    if lit:
        _halo(img, 16, 44, 15.5, 3.6, DAWN, 220)
    _shadow(img, 16, 44, 9, 2.2)
    s = _layer(32, 48)
    _drum(s, 16, 42, 7.5, 2, 2, NAVE_STONE[1:5], [(1, NAVE_STONE[4]), (0.7, NAVE_STONE[3])], [(1, GOLD[:3])])
    _columns(s, 14, 27, 15, "5321", STEEL)
    for y, half in ((31, 3), (36, 4), (39, 3)):
        _rows(s, 16 - half, y, 2 * half, "42" if half == 3 else "431", GOLD)
    _drum(s, 16, 25, 8, 2, 2, GOLD[:4], [(1, GOLD[3]), (0.8, GOLD[1])])
    tube = [NIGHT[2], NIGHT[3], STEEL[2], STEEL[3], STEEL[4]] if not lit else [GOLD[1], GOLD[2], GOLD[3], GOLD[4], WHITE]
    for y in range(13, 26):
        glow = 0.25 * (y < 18) if lit else 0
        for k in range(7):
            put_px(s, 13 + k, y, _pick(tube, 0.95 - abs(k - 1.5) * 0.17 + glow - (y - 13) * 0.02))
    _rows(s, 13, 22, 7, "32" if lit else "10", CYAN)
    fill_rect(s, 15, 11, 2, 2, INK)
    _finish(img, s)
    if lit:
        fire = _layer(32, 48)
        _grid(fire, 11, 1, FLAME, {"o": ORANGE[2], "y": GOLD[3], "w": WHITE})
        _aura(fire, DAWN, (190, 120, 70))
        img.alpha_composite(fire)
    else:  # un filet de fumée froide
        for i, x in enumerate((16, 16, 17, 17, 16, 15, 15, 16)):
            put_px(img, x, 10 - i, _alpha(STEEL[3], 150 - i * 14))
    return img


# ---------------------------------------------------------------- Banc de serveurs (2 x 64x40)

def _baie(frame):
    """Banc d'église fait de baies de serveurs : jouées gothiques, trois lames de diodes, câbles au pied."""
    img = _layer(64, 40)
    _halo(img, 32, 36, 31.5, 3.6, CYAN, 150)
    _shadow(img, 32, 36, 30, 2.6)
    s = _layer(64, 40)
    _rows(s, 6, 8, 52, "5443", NAVE_STONE)
    for x in range(12, 54, 6):
        fill_rect(s, x, 9, 4, 1, INK)
    fill_rect(s, 7, 12, 50, 22, NAVE_STONE[1])
    for i in range(3):
        y = 13 + i * 7
        _rows(s, 8, y, 48, "433221", STEEL)
        for x in range(10, 24, 2):
            fill_rect(s, x, y + 1, 1, 4, INK)
        fill_rect(s, 25, y + 1, 24, 4, NIGHT[0])
        for k in range(11):
            n = hash2d(k, i, 17)
            put_px(s, 26 + k * 2, y + 2, LEDS[n % 5] if (n + frame) % 2 else NIGHT[2])
            put_px(s, 26 + k * 2, y + 3, LEDS[(n // 5) % 5] if (n // 3 + frame) % 2 else NIGHT[2])
        fill_rect(s, 51, y + 2, 3, 2, (GREEN[2], CYAN[3])[(i + frame) % 2])
    _finish(img, s)
    ends = _layer(64, 40)
    for x, tones in ((2, "543321"), (56, "433210")):
        _columns(ends, x, 9, 28, tones, NAVE_STONE)
        _grid(ends, x - 1, 1, ["...oo...", "..ooho..", ".oohhoo.", ".ohhooo.", "..ohoo..", "...oo...", "..oooo..", ".oooooo."],
              {"o": NAVE_STONE[3], "h": NAVE_STONE[5]})
        poly(ends, _lancet(x + 2.5, 18, 1, 2, 32), INK)
        fill_rect(ends, x + 2, 18, 1, 14, CYAN[2] if frame else CYAN[1])
    return _finish(img, ends)


# ---------------------------------------------------------------- Berceau : cuve à mémoire (4 x 48x80)

DEEP = [NIGHT[1], CYAN[0], lerp_color(CYAN[0], CYAN[1], 0.5), CYAN[1], lerp_color(CYAN[1], CYAN[2], 0.5), CYAN[2]]
# x, départ, taille, dorée ? : des souvenirs qui remontent
BUBBLES = [(12, 3, 0, 0), (13, 30, 2, 1), (12, 42, 1, 0), (32, 8, 1, 0), (36, 36, 0, 1), (32, 24, 2, 0), (30, 46, 0, 0),
           (17, 15, 1, 0), (34, 40, 1, 1), (14, 22, 0, 1)]
BUBBLE = [["o"], ["Wo", "oo"], [".oo.", "oW.o", "o..o", ".oo."]]


def _berceau_liquid(s, frame):
    """Cylindre de liquide : cœur lumineux autour du prisme, surface en haut, bulles qui montent."""
    for y in range(12, 67):
        for x in range(8, 40):
            u = abs(x + 0.5 - 24) / 16
            d = math.hypot(x + 0.5 - 24, (y + 0.5 - 40) * 0.6) / 17
            beam = 0.16 * (y > 46 and abs(x + 0.5 - 24) < 3 + (y - 46) * 0.25)
            put_px(s, x, y, _pick(DEEP, 0.98 - 0.5 * u ** 3 - 0.62 * d + beam))
    fill_rect(s, 8, 12, 32, 5, NIGHT[1])
    fill_ellipse(s, 24, 17, 16, 2.4, CYAN[1])
    fill_ellipse(s, 23, 16.8, 13, 1.5, CYAN[2])
    for x, start, size, golden in BUBBLES:
        _grid(s, x, 62 - (start + frame * 11) % 44, BUBBLE[size], {"o": GOLD[3] if golden else CYAN[4], "W": WHITE})


def _berceau(frame):
    """Cuve à mémoire : le prisme flotte dans sa monture d'or, bercé par la lumière ; image 4, vidée."""
    empty = frame == 4
    img = _layer(48, 80)
    _halo(img, 24, 74, 23.5, 5, CYAN, 200)
    _shadow(img, 24, 75, 21, 3.6)
    s = _layer(48, 80)
    _drum(s, 24, 67, 20, 3.4, 9, STEEL[1:5], [(1, STEEL[4]), (0.86, NIGHT[1])], [(0, GOLD), (7, GOLD[:3])])
    if empty:
        for x in range(8, 40):
            fill_rect(s, x, 12, 1, 55, NIGHT[1 if abs(x + 0.5 - 24) > 9 else 2])
    else:
        _berceau_liquid(s, frame)
    for rx, ry, col in ((15, 2.2, CYAN[3]), (12.5, 1.7, GOLD[3]), (8, 1, GOLD[4])):  # dépôt doré, comme du miel
        fill_ellipse(s, 24, 66.5, rx, ry, col)
    _rows(s, 18, 72, 12, "4321", GOLD)  # plaque du concepteur
    fill_rect(s, 20, 73, 8, 1, GOLD[0])
    for side in (-1, 1):  # la monture : deux bras courbes qui n'osent pas toucher
        _path(s, [(24 + side * k, y) for k, y in ((4, 65), (9, 61), (12, 55), (11, 49))], GOLD[1], 2)
        _path(s, [(23.5 + side * k, y) for k, y in ((4, 64), (9, 60), (12, 54), (11, 48))], GOLD[3])
    bob = (0, 1, 1, 0, -3)[frame]
    if not empty:
        core = _layer(48, 80)
        _prism(core, 24, 40 - bob, 7.5, 32, frame / 4)
        _aura(core, CYAN[1:], (235, 160, 110))
        s.alpha_composite(core)
    _path(s, [(24, 18), (24, 22 - bob)], STEEL[3] if empty else WHITE)
    # reflets du verre
    for x, y, h, col in ((10, 19, 26, WHITE), (11, 19, 22, CYAN[4]), (10, 49, 6, CYAN[4]), (37, 22, 34, CYAN[3])):
        fill_rect(s, x, y, 1, h, col)
    _drum(s, 24, 6, 18, 3, 6, STEEL[1:], [(1, STEEL[5]), (0.8, STEEL[3]), (0.45, STEEL[1])], [(5, GOLD), (4, GOLD[2:])])
    _finish(img, s)
    return img


# ---------------------------------------------------------------- Le soleil de HELIA (4 x 160x160)

SUN_X, SUN_Y, SUN_R = 80, 65, 40
SUN_CRACK = [(103, 1, 0), (98, 9, 1.5), (100, 16, 1.5), (92, 25, 2.5), (95, 33, 2.5), (86, 42, 4), (89, 50, 3.5),
             (79, 60, 4.5), (83, 69, 4), (75, 78, 3), (78, 86, 2.5), (71, 96, 1), (69, 103, 0)]
SUN_BRANCHES = [[(92, 25), (84, 21), (80, 13)], [(85, 42), (74, 39), (68, 31), (63, 31)],
                [(84, 69), (93, 73), (98, 81)], [(76, 79), (66, 80), (61, 86)]]


SUN_TONES = [(0.42, WHITE), (0.64, GOLD[4]), (0.81, lerp_color(GOLD[3], GOLD[4], 0.45)), (0.93, GOLD[3]),
             (1.0, GOLD[2])]
SUN_FLAMES = [(5, ORANGE[2], 255), (9, CORAL[1], 210), (13, MAGENTA[1], 150)]
# Estrade d'émail : dessus doré par le soleil, chant dans l'ombre froide, arête et filet d'or.
SUNLIT = [(1.0, STEEL[4]), (0.86, STEEL[5]), (0.68, lerp_color(STEEL[5], GOLD[4], 0.7)), (0.48, GOLD[4])]
DAIS_TRIMS = [(0, STEEL[3:] + [WHITE]), (2, GOLD[:3])]


def _sun_glow(img, frame):
    """Plasma en nappes nettes qui ondulent, bordé de flammèches du corail à la nuit."""
    beat = frame * math.tau / 4
    for y in range(img.height):
        for x in range(img.width):
            dx, dy = x + 0.5 - SUN_X, y + 0.5 - SUN_Y
            r, a = math.hypot(dx, dy), math.atan2(dy, dx)
            if r > SUN_R:
                lick = abs(math.sin(9 * a + beat / 2)) * 3 + 1.5 * math.sin(5 * a - beat)
                for reach, col, alpha in SUN_FLAMES:
                    if r - SUN_R < reach + lick - 2:
                        img.putpixel((x, y), _alpha(col, alpha))
                        break
                continue
            d = min(1.0, r / SUN_R + 0.022 * math.sin(6 * a + beat) + 0.016 * math.sin(13 * a - beat))
            img.putpixel((x, y), next(col for limit, col in SUN_TONES if d <= limit))


def _sun_ring(s, frame):
    """Grand anneau d'or segmenté : joints, lampes qui défilent."""
    _annulus(s, SUN_X, SUN_Y, 56, 62.5, _torus(GOLD))
    for i in range(24):
        a = i * math.tau / 24
        _path(s, [(SUN_X - 0.5 + math.cos(a) * r, SUN_Y - 0.5 + math.sin(a) * r) for r in (56.5, 62)], GOLD[0])
    for i in range(12):
        a = (i + 0.5) * math.tau / 12
        x, y = round(SUN_X - 1 + math.cos(a) * 59.2), round(SUN_Y - 1 + math.sin(a) * 59.2)
        fill_rect(s, x - 1, y, 4, 2, GOLD[0])
        fill_rect(s, x, y - 1, 2, 4, GOLD[0])
        fill_rect(s, x, y, 2, 2, WHITE if (i + frame) % 4 == 0 else GOLD[2])


def _sun_emitters(img, frame):
    """Huit bobines braquées sur le plasma : c'est une machine qui le tient."""
    s = _layer(*img.size)
    for i in range(8):
        a = (i + 0.5) * math.tau / 8
        ux, uy = math.cos(a), math.sin(a)
        for r in range(46, 57):
            half = 1.5 if r < 48 else 3.4 if r % 3 else 2.4
            for k in range(-8, 9):
                w = k / 2
                if abs(w) <= half:
                    light = 0.55 + 0.45 * (w / 3.5) * (0.6 * uy - 0.8 * ux)
                    put_px(s, math.floor(SUN_X + ux * r - uy * w), math.floor(SUN_Y + uy * r + ux * w),
                           WHITE if r < 47 else _pick(STEEL, light) if r % 3 else GOLD[1 + (i + frame) % 4 // 3])
    return _finish(img, s)


def _sun_orbit(img, frame, front):
    """Anneau équatorial incliné : la moitié arrière passe derrière le disque, l'avant devant, à contre-jour."""
    s = _layer(*img.size)
    start = 0 if front else 0.5
    for i in range(361):
        x, y = _orbit(SUN_X, SUN_Y, 76, 19, -0.3, start + i / 720)
        for k, tone in enumerate("4211" if front else "3100"):
            put_px(s, round(x), round(y) - 2 + k, GOLD[0 if i % 30 == 15 else int(tone)])
    for i in range(8):  # curseurs : un huitième de tour par cycle, la boucle est invisible
        t = (i + frame / 4) / 8
        if (t < 0.5) == front:
            x, y = (round(v) for v in _orbit(SUN_X, SUN_Y, 76, 19, -0.3, t))
            fill_ellipse(s, x + 0.5, y, 3.5, 3.5, GOLD[1])
            fill_ellipse(s, x, y - 0.5, 2.6, 2.6, GOLD[3])
            fill_rect(s, x - 1, y - 2, 2, 2, WHITE)
    return _finish(img, s)


def _sun_piston(s, side):
    """Vérin entre l'estrade et le bout du croissant (side = -1 à gauche, 1 à droite)."""
    for (xa, ya), (xb, yb), half, tones in (((56, 142), (48, 124), 4, "1343221"), ((49, 126), (42, 106), 2, "4531")):
        for y in range(yb, ya):
            x = SUN_X + side * (xb + (xa - xb) * (y - yb) / (ya - yb))
            for k, tone in enumerate(tones):
                put_px(s, round(x) - half + k, y, STEEL[int(tone)] if (ya - y) % 6 else GOLD[1])


def _sun_crescent(turn, side):
    """Croissant d'émail à contre-jour : seul le bord tourné vers le soleil s'embrase."""
    if not 0.09 < turn < 0.41:
        return None
    if side < -0.55:
        return GOLD[4] if side < -0.75 else GOLD[2]
    return _pick(STEEL[:5], 0.75 - 0.45 * side - 0.3 * math.cos(turn * math.tau))


def _sun_cradle(img):
    """Croissant d'émail porté par deux vérins, estrade ronde, escalier, pupitre aux trois prismes."""
    s = _layer(160, 160)
    _drum(s, 80, 147, 75, 8, 4, STEEL[:4], SUNLIT, DAIS_TRIMS)
    _drum(s, 80, 141, 58, 6.5, 4, STEEL[:4], SUNLIT, DAIS_TRIMS)
    for side in (-1, 1):
        _sun_piston(s, side)
    _drum(s, 80, 135, 36, 5, 4, STEEL[:4], SUNLIT, DAIS_TRIMS)
    _finish(img, s)
    s = _layer(160, 160)
    _annulus(s, SUN_X, SUN_Y, 63, 71, _sun_crescent)
    for a in (0.09, 0.41):
        x, y = SUN_X + math.cos(a * math.tau) * 67, SUN_Y + math.sin(a * math.tau) * 67
        for r, off, tone in ((5, 0, 1), (4, 0.7, 2), (2, 1.4, 4)):
            fill_ellipse(s, x - off, y - off, r, r, GOLD[tone])
    _finish(img, s)
    s = _layer(160, 160)
    for i in range(6):  # escalier : nez de marche éclairé, contremarche dans l'ombre
        half = 9 + i
        _rows(s, 80 - half, 140 + i * 3, 2 * half, "8", [GOLD[4]] * 9)
        _rows(s, 80 - half, 141 + i * 3, 2 * half, "42", STEEL)
    _finish(img, s)
    s = _layer(160, 160)
    poly(s, [(70, 126), (89, 126), (92, 141), (67, 141)], STEEL[4])
    poly(s, [(84, 126), (89, 126), (92, 141), (86, 141)], STEEL[2])
    poly(s, [(70, 126), (72, 126), (70, 141), (67, 141)], STEEL[5])
    _rows(s, 69, 125, 22, "421", GOLD)
    for x, r in ((71, CYAN), (78, VIOLET), (85, MAGENTA)):
        fill_rect(s, x, 130, 4, 8, INK)
        fill_rect(s, x + 1, 131, 2, 6, r[2])
        fill_rect(s, x + 1, 131, 1, 4, r[-1])
    _finish(img, s)


def _soleil(frame):
    """Le soleil artificiel : plasma fendu par la Rémanence, anneaux mécaniques, estrade d'émail."""
    plasma = _layer(160, 160)
    _sun_glow(plasma, frame)
    img = _sun_orbit(_layer(160, 160), frame, False)
    img.paste((0, 0, 0, 0), mask=plasma.getchannel("A").point(lambda a: 255 * (a > 0)))  # flammes translucides
    _sun_cradle(img)
    ring = _layer(160, 160)
    _sun_ring(ring, frame)
    _finish(img, ring)
    img.alpha_composite(plasma)
    _sun_emitters(img, frame)
    img.alpha_composite(_tear((160, 160), SUN_CRACK, SUN_BRANCHES, frame))
    return _sun_orbit(img, frame, True)


# ---------------------------------------------------------------- Statue dorée de HELIA (64x96)

BULLION = [lerp_color(GOLD[0], NIGHT[1], 0.5), GOLD[0], GOLD[1], lerp_color(GOLD[1], GOLD[2], 0.6), GOLD[2], GOLD[3], GOLD[4]]
MARBLE = [STEEL[1], STEEL[2], STEEL[3], STEEL[4], STEEL[5], WHITE]
# Silhouette de la robe : (y, demi-largeur) des épaules aux pieds.
GOWN = [(35, 6), (38, 7), (42, 6), (47, 4.2), (52, 6), (57, 7), (66, 7.4), (74, 11)]
# Modelé du métal poli, de la gauche vers la droite : éclat, ombre, reflet du bord.
POLISH = "3456665443321112"
HEAD = ["...HHHhh...", "..HHHhhhh..", ".HHhHHhhhd.", ".HhHffmhhd.", "HHhffffmhdd", "HhhffffmmHd", "Hhbbffbbmhd", "HhfffffmmHd",
        "hhffffnmmhd", "hHfffnnmmdd", ".hffrrrmdd.", ".hHffmmmdd.", "..h.fmd.d.."]
HEAD_TONES = {"H": BULLION[5], "h": BULLION[3], "d": BULLION[1], "f": BULLION[6], "m": BULLION[4], "n": BULLION[4],
              "b": BULLION[0], "r": BULLION[2]}


def _statue_gown(s):
    """Robe à plis tuyautés, serrée à la taille, évasée sur le socle."""
    for (ya, wa), (yb, wb) in zip(GOWN, GOWN[1:]):
        for y in range(ya, yb):
            half = wa + (wb - wa) * (y - ya) / (yb - ya)
            for x in range(math.floor(32 - half + 0.5), math.floor(32 + half + 0.5)):
                u = min(0.999, (x + 0.5 - 32 + half) / (2 * half))
                fold = int(u * 7 % 1 * 3) if y > 48 else 1
                put_px(s, x, y, BULLION[max(0, min(6, int(POLISH[int(u * 16)]) + (1, 0, -2)[fold]))])
    _path(s, [(28, 41), (31, 43), (35, 41)], BULLION[2])
    _rows(s, 28, 46, 8, "64", BULLION)


def _statue_arms(s):
    """Bras levés et voile qui en retombe."""
    for side in (-1, 1):
        veil = [(32 + side * k, y) for k, y in ((11, 27), (15, 38), (14, 50), (17, 62), (11, 57), (8, 46), (7, 36))]
        poly(s, veil, BULLION[3 if side < 0 else 1])
        _path(s, veil[:4], BULLION[5 if side < 0 else 3])
        _path(s, [(32 + side * k, y) for k, y in ((10, 30), (12, 40), (11, 50), (13, 59))], BULLION[1 if side < 0 else 0])
        arm = [(32 + side * k - (side < 0), y) for k, y in ((6, 36), (12, 28), (9, 20))]
        _path(s, arm, BULLION[2 if side < 0 else 1], 5)
        _path(s, arm, BULLION[4 if side < 0 else 3], 3)
        _path(s, [(x - 1, y) for x, y in arm], BULLION[6 if side < 0 else 5])


def _statue(_frame):
    """Statue dorée : HELIA tend au ciel le demi-soleil de la marque, un voile aux bras."""
    img = _layer(64, 96)
    _halo(img, 32, 91, 31, 4.6, DAWN, 150)
    _shadow(img, 32, 91, 25, 3.4)
    s = _layer(64, 96)
    for x, y, w, tones in ((9, 88, 46, "54321"), (13, 77, 38, "44433333332"), (10, 73, 44, "5542")):
        _rows(s, x, y, w, tones, MARBLE)
        fill_rect(s, x + w - 4, y + 1, 4, len(tones) - 1, MARBLE[1])
        fill_rect(s, x, y, 1, len(tones), MARBLE[5])
    fill_rect(s, 9, 89, 46, 1, GOLD[2])
    _text(s, 16, 79, "HELIA", GOLD[1])
    _finish(img, s)
    s = _layer(64, 96)
    _statue_arms(s)
    _finish(img, s)
    s = _layer(64, 96)
    _statue_gown(s)
    fill_rect(s, 30, 33, 4, 4, BULLION[3])
    _finish(img, s)
    s = _layer(64, 96)
    _grid(s, 26, 21, HEAD, HEAD_TONES)
    _helia(s, 32, 16, 9, [GOLD[1], GOLD[1], GOLD[2], GOLD[2], GOLD[4]], 3)
    _rows(s, 18, 16, 28, "431", GOLD)
    return _finish(img, s)


# ---------------------------------------------------------------- Ascenseur (2 x 64x80)

def _lift_front(s, opened):
    """Portique de marbre : pilastres, linteau à degrés, cadran d'étages en demi-soleil."""
    _rows(s, 9, 6, 46, "54", MARBLE)
    _rows(s, 5, 8, 54, "5443333333333", MARBLE)
    _rows(s, 9, 7, 46, "2", GOLD)
    for x, tones in ((3, "554443321"), (52, "544433210")):
        _columns(s, x, 20, 57, tones, MARBLE)
        fill_rect(s, x + 4, 24, 1, 48, GOLD[2])
        fill_rect(s, x + 5, 24, 1, 48, GOLD[1])
        _rows(s, x - 1, 20, 11, "431", GOLD)
        _rows(s, x - 1, 72, 11, "54321", MARBLE)
    # cadran : chaque rayon est un étage
    fill_ellipse(s, 32, 19, 13, 13, GOLD[1])
    fill_ellipse(s, 32, 19, 12, 12, NIGHT[1])
    for i in range(1, 8):
        a = math.pi * i / 8
        lit = opened or i < 6
        _path(s, [(31.5 - math.cos(a) * r, 18.5 - math.sin(a) * r) for r in (8, 10.5)], GOLD[3] if lit else GOLD[1])
    fill_ellipse(s, 32, 19, 5.5, 5.5, GOLD[2])
    fill_ellipse(s, 31, 18.5, 4, 4, GOLD[4])
    fill_rect(s, 12, 19, 40, 4, MARBLE[3])
    _rows(s, 12, 19, 40, "431", GOLD)


def _lift_doors(s):
    """Deux vantaux de laiton brossé, gravés d'un soleil levant que la fente partage."""
    for x in range(13, 51):
        u = (x - 13) % 19 / 19
        for y in range(22, 75):
            dx, dy = x + 0.5 - 32, 75 - y
            r, turn = math.hypot(dx, dy), math.atan2(dy, dx) / math.pi * 12
            tone = 4 if u < 0.12 else 3 if u < 0.75 else 2
            if r < 11:
                tone = 6 if r < 9.5 else 1
            elif r > 14 and abs(turn % 1 - 0.5) < 0.17:
                tone = 6 if turn > 6 else 5
            elif 40 < r < 41.5 or 52 < r < 53:
                tone = 1
            put_px(s, x, y, BULLION[tone])
    fill_rect(s, 31, 22, 2, 53, INK)
    fill_rect(s, 13, 22, 38, 2, BULLION[1])


def _lift_cabin(s):
    """Cabine ouverte : plafonnier, parois en fuite, miroir, main courante, soleil au sol."""
    fill_rect(s, 13, 22, 38, 53, GOLD[2])
    poly(s, [(13, 22), (20, 29), (20, 63), (13, 74)], BULLION[3])
    poly(s, [(50, 22), (43, 29), (43, 63), (50, 74)], BULLION[2])
    fill_rect(s, 21, 29, 22, 34, GOLD[3])
    fill_rect(s, 23, 32, 18, 21, GOLD[4])
    for k, col in ((0, WHITE), (3, WHITE), (9, WHITE)):
        _path(s, [(25 + k, 51), (25 + k + 8, 34)], col)
    _rows(s, 21, 55, 22, "41", GOLD)
    poly(s, [(13, 22), (50, 22), (43, 29), (20, 29)], GOLD[4])
    poly(s, [(19, 24), (44, 24), (41, 27), (22, 27)], WHITE)
    poly(s, [(20, 63), (43, 63), (50, 74), (13, 74)], MARBLE[4])
    fill_ellipse(s, 32, 69, 9, 3.4, GOLD[3])
    fill_ellipse(s, 32, 69, 6, 2, GOLD[4])
    for x in (13, 47):  # vantaux rentrés
        _columns(s, x, 22, 53, "5320" if x < 30 else "0432", BULLION)


def _ascenseur(opened):
    """Ascenseur de la Tour : laiton gravé d'un soleil ; ouvert, sa lumière coule sur le sol."""
    img = _layer(64, 80)
    if opened:
        _halo(img, 32, 76, 31.5, 3.8, DAWN, 235)
    s = _layer(64, 80)
    _lift_front(s, opened)
    (_lift_cabin if opened else _lift_doors)(s)
    _rows(s, 11, 75, 42, "531", MARBLE)
    if opened:
        _rows(s, 14, 75, 36, "43", GOLD)
    fill_rect(s, 54, 44, 5, 9, INK)
    fill_rect(s, 55, 45, 3, 7, NIGHT[1])
    _grid(s, 55, 46, [".o.", "ooo"], {"o": GOLD[4] if opened else CYAN[3]})
    _grid(s, 55, 49, ["ooo", ".o."], {"o": NIGHT[3]})
    return _finish(img, s)


# ---------------------------------------------------------------- Bureau de la Tour (96x56)

# Un petit garçon devant un train à vapeur.
PHOTO = ["ssssssssswwwsss", "sshhhsssssswwws", "shhhhhssssssLss", "shfffhssssssLss", "sfbfbfsLLLLLLLs", "sfffffsLllllLLs",
         "ssfffssLLLLLLLL", "scccccsLLLLLLLL", "scccccsRRLRRLRR", "scccccsRR.RR.RR", "ggggggggggggggg"]
PHOTO_TONES = {"s": GOLD[3], "w": WHITE, "h": RUST[0], "f": GOLD[4], "b": INK, "c": CYAN[2], "L": NIGHT[2], "l": NIGHT[4],
               "R": RED[1], ".": INK, "g": RUST[1]}


def _bureau_chair(s):
    """Fauteuil à haut dossier, capitonné de blanc, cerclé d'or."""
    poly(s, [(43, 6), (47, 2), (60, 2), (64, 6), (65, 28), (42, 28)], GOLD[2])
    poly(s, [(45, 7), (48, 4), (59, 4), (62, 7), (63, 28), (44, 28)], MARBLE[4])
    poly(s, [(56, 4), (59, 4), (62, 7), (63, 28), (58, 28)], MARBLE[2])
    _path(s, [(43, 7), (47, 3), (57, 3)], GOLD[4])
    for y in (10, 17):
        fill_rect(s, 46, y, 16, 1, MARBLE[3])
        for x in (49, 54, 58):
            put_px(s, x, y, MARBLE[1])
            put_px(s, x - 1, y - 1, MARBLE[5])


def _bureau_desk(s):
    """Plateau de marbre veiné, façade blanche au demi-soleil, filets d'or."""
    poly(s, [(9, 23), (86, 23), (91, 32), (4, 32)], MARBLE[4])
    poly(s, [(9, 23), (30, 23), (27, 32), (4, 32)], MARBLE[5])
    for pts in ([(20, 24), (26, 27), (24, 31)], [(58, 24), (63, 28), (72, 29), (76, 31)]):
        _path(s, pts, MARBLE[2])
    _rows(s, 4, 32, 88, "542", MARBLE)
    fill_rect(s, 4, 34, 88, 1, GOLD[2])
    for x, w in ((8, 22), (66, 22)):  # caissons
        _rows(s, x, 35, w, "33333333222221", MARBLE)
        fill_rect(s, x, 35, 1, 14, MARBLE[5])
        fill_rect(s, x + w - 3, 35, 3, 14, MARBLE[1])
        for y in (39, 44):
            fill_rect(s, x, y, w, 1, MARBLE[0])
            _rows(s, x + 7, y - 2, 6, "3", GOLD)
        _rows(s, x - 1, 49, w + 2, "31", GOLD)
    _rows(s, 30, 35, 36, "111111111100", MARBLE)
    fill_rect(s, 31, 36, 34, 10, NIGHT[1])
    _helia(s, 48, 43, 5, [GOLD[1], GOLD[1], GOLD[2], GOLD[3], GOLD[4]], 2)
    fill_rect(s, 38, 43, 20, 1, GOLD[2])


def _bureau_moon(s):
    """Loupiote éteinte : un croissant de lune qui dort sur son pied."""
    for y in range(8, 24):
        for x in range(72, 90):
            outer, inner = math.hypot(x + 0.5 - 81, y + 0.5 - 15.5), math.hypot(x + 0.5 - 84, y + 0.5 - 14)
            if outer < 7 and inner > 5:
                put_px(s, x, y, STEEL[2 if inner < 6 else 5 if outer > 5.6 and x < 80 else 3 if y > 18 else 4])
    _path(s, [(76, 15), (77, 16), (78, 15)], NIGHT[2])
    _columns(s, 80, 22, 4, "32", GOLD)
    _rows(s, 76, 26, 10, "42", GOLD)


def _bureau_things(img, personal):
    """Sur le bureau : le contrat de 62 pages et son stylo ; chez Ève, une photo et une loupiote."""
    s = _layer(96, 56)
    for i in range(4):
        _rows(s, 58 - i % 2, 27 - i, 11, "5", STEEL)
        fill_rect(s, 58 - i % 2, 28 - i, 11, 1, STEEL[2])
    poly(s, [(57, 22), (67, 22), (68, 25), (56, 25)], WHITE)
    fill_rect(s, 58, 23, 6, 1, STEEL[3])
    _path(s, [(63, 25), (69, 21)], GOLD[2])
    _finish(img, s)
    if not personal:
        return
    s = _layer(96, 56)
    fill_rect(s, 7, 15, 17, 13, GOLD[2])
    _rows(s, 7, 15, 17, "4", GOLD)
    _grid(s, 8, 16, PHOTO, PHOTO_TONES)
    _bureau_moon(s)
    _finish(img, s)


CURVE = [0, 1, 1, 2, 3, 3, 5, 6, 6, 8, 9, 9, 11, 12]


def _bureau_holo(img):
    """Écran holographique posé dans l'air : la courbe des abonnés ne sait que monter."""
    holo = _layer(96, 56)
    poly(holo, [(25, 3), (43, 5), (43, 20), (25, 21)], _alpha(CYAN[1], 170))
    _path(holo, [(25, 3), (43, 5), (43, 20), (25, 21), (25, 3)], CYAN[3])
    for i, h in enumerate(CURVE):
        fill_rect(holo, 27 + i, 18 - h, 1, h + 1, _alpha(CYAN[2], 150))
        put_px(holo, 27 + i, 18 - h, GOLD[4])
        put_px(holo, 27 + i, 17 - h, GOLD[3])
    _aura(holo, CYAN, (110, 70))
    img.alpha_composite(holo)


def _bureau(frame):
    """Bureau de direction : marbre et or, une courbe qui monte, et deux objets qui ne sont pas à vendre ; image 1, guichet."""
    img = _layer(96, 56)
    _shadow(img, 48, 50, 45, 4.4)
    s = _layer(96, 56)
    _bureau_chair(s)
    _finish(img, s)
    s = _layer(96, 56)
    _bureau_desk(s)
    _finish(img, s)
    _bureau_things(img, frame == 0)
    _bureau_holo(img)
    return img


# ---------------------------------------------------------------- Mur d'écrans (4 x 64x48)

GROWTH = [0, 1, 1, 2, 2, 3, 3, 3, 4, 5, 5, 6, 6, 7, 8, 8, 9, 9, 10, 11, 12, 12, 13, 14, 15, 15, 16, 17, 18, 18, 19, 20]


def _ecran_graph(s, frame):
    """Grand écran : la courbe des abonnements se trace, point brillant en tête."""
    fill_rect(s, 3, 4, 38, 25, CYAN[0])
    for x in range(8, 41, 6):
        fill_rect(s, x, 4, 1, 25, lerp_color(CYAN[0], CYAN[1], 0.4))
    for y in range(9, 29, 5):
        fill_rect(s, 3, y, 38, 1, lerp_color(CYAN[0], CYAN[1], 0.4))
    shown = 14 + frame * 6
    for i, h in enumerate(GROWTH[:shown]):
        fill_rect(s, 5 + i, 27 - h, 1, h + 1, CYAN[1] if i % 2 else lerp_color(CYAN[1], CYAN[2], 0.5))
        fill_rect(s, 5 + i, 26 - h, 1, 2, GOLD[3])
    fill_rect(s, 3 + shown, 24 - GROWTH[shown - 1], 3, 3, WHITE)
    fill_rect(s, 3, 28, 38, 1, CYAN[2])


def _ecran_side(s, frame):
    """Écrans de droite : régions qui oscillent, et AUBE qui surveille en souriant."""
    fill_rect(s, 43, 4, 18, 11, VIOLET[0])
    for i in range(5):
        h = 3 + hash2d(i, frame, 8) % 6
        fill_rect(s, 45 + i * 3, 14 - h, 2, h, MAGENTA[2] if i % 2 else VIOLET[3])
        fill_rect(s, 45 + i * 3, 14 - h, 2, 1, WHITE)
    fill_rect(s, 43, 17, 18, 12, CYAN[1])
    for x in (47, 54):
        fill_rect(s, x, 20 if frame != 3 else 22, 3, 3 if frame != 3 else 1, WHITE)
    _path(s, [(47, 25), (48, 26), (55, 26), (56, 25)], WHITE)


def _ecran(frame):
    """Mur d'écrans de la salle de contrôle : tout monte, personne ne résilie."""
    img = _layer(64, 48)
    _halo(img, 32, 45, 31.5, 2.8, CYAN, 190)
    s = _layer(64, 48)
    _rows(s, 12, 41, 40, "332110", STEEL)
    for x in range(16, 48, 4):
        put_px(s, x, 42, (GREEN[2], CYAN[2], GOLD[3], RED[2])[(x // 4 + frame) % 4])
    _finish(img, s)
    s = _layer(64, 48)
    fill_rect(s, 1, 2, 62, 39, STEEL[1])
    _rows(s, 1, 2, 62, "3", STEEL)
    fill_rect(s, 1, 2, 1, 39, STEEL[3])
    fill_rect(s, 1, 40, 62, 1, GOLD[2])
    for x, y, w, h in ((2, 3, 40, 27), (42, 3, 20, 13), (42, 16, 20, 14), (2, 31, 60, 9)):
        fill_rect(s, x, y, w, h, INK)
    _ecran_graph(s, frame)
    _ecran_side(s, frame)
    _tiny(s, 10, 34, "0", GOLD[4] if frame % 2 else GOLD[2])
    _tiny(s, 17, 34, "RÉSILIATION", STEEL[5])
    return _finish(img, s)


# id : (dessin d'une image, nombre d'images, largeur, hauteur)
PROPS = {
    "rame": (_rame, 2, 160, 72),
    "tourniquet": (_tourniquet, 2, 32, 48),
    "lecteur": (_lecteur, 5, 64, 80),
    "horloge": (_horloge, 1, 32, 64),
    "tente": (_tente, 2, 64, 48),
    "generateur": (_generateur, 2, 48, 48),
    "lit": (_lit, 2, 64, 48),
    "moniteur": (_moniteur, 4, 32, 48),
    "archive": (_archive, 2, 32, 48),
    "berceau": (_berceau, 5, 48, 80),
    "accueil": (_accueil, 2, 96, 56),
    "autel": (_autel, 5, 96, 96),
    "vitrail": (_vitrail, 4, 64, 96),
    "cierge": (_cierge, 2, 32, 48),
    "baie": (_baie, 2, 64, 40),
    "soleil": (_soleil, 4, 160, 160),
    "bureau": (_bureau, 2, 96, 56),
    "ascenseur": (_ascenseur, 2, 64, 80),
    "statue": (_statue, 1, 64, 96),
    "ecran": (_ecran, 4, 64, 48),
}


def build_all(root: str) -> None:
    """Écrit chaque bande du lot B dans assets/props/."""
    out = os.path.join(root, "assets", "props")
    os.makedirs(out, exist_ok=True)
    for prop_id, (draw, count, w, h) in PROPS.items():
        frames = [draw(i) for i in range(count)]
        assert all(f.size == (w, h) for f in frames), prop_id
        strip(frames, w, h).save(os.path.join(out, prop_id + ".png"))


if __name__ == "__main__":
    build_all(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
