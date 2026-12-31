"""Tuiles et obstacles des cartes, un jeu par thème : sols, voie guidée, eau, parasites, bâtiments."""

import math
import os
import random

from PIL import Image

from art_common import (
    CONCRETE, CYAN, GOLD, GREEN, INK, MAGENTA, NIGHT, ORANGE, RED, RUST, SHADOW, STEEL, VIOLET, WHITE,
    add_outline, draw_line_px, fill_ellipse, fill_rect, glow_on_empty, hash2d, lerp_color, poly, put_px,
    ramp, tint_near,
)

TILE = 32
TREE_W, TREE_H = 48, 56
N, E, S, W = 1, 2, 4, 8  # bits des masques : côté fermé
CLEAR = (0, 0, 0, 0)
FAR = 99


# --- Outils communs --------------------------------------------------------------

def paint(fn, w=TILE, h=TILE):
    """Image dont chaque pixel vaut fn(x, y) ; None = transparent."""
    img = Image.new("RGBA", (w, h), CLEAR)
    px = img.load()
    for y in range(h):
        for x in range(w):
            col = fn(x, y)
            if col is not None:
                px[x, y] = col
    return img


def noise(x, y, cw, ch, seed):
    """Bruit lisse 0..1 périodique sur une case : ses taches traversent les bords sans couture."""
    nx, ny = TILE // cw, TILE // ch
    ix, iy = x // cw, y // ch
    fx, fy = (x % cw) / cw, (y % ch) / ch
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)

    def knot(i, j):
        return hash2d(i % nx, j % ny, seed) % 1000 / 999

    top = knot(ix, iy) * (1 - fx) + knot(ix + 1, iy) * fx
    low = knot(ix, iy + 1) * (1 - fx) + knot(ix + 1, iy + 1) * fx
    return top * (1 - fy) + low * fy


def patches(x, y, variant, seed):
    """Bruit commun aux quatre variantes près des bords, propre à chacune au centre : elles se raccordent toutes."""
    k = min(1.0, min(x, y, 31 - x, 31 - y) / 7)
    return noise(x, y, 8, 8, seed) * (1 - k) + noise(x, y, 8, 8, seed + 1 + variant) * k


def fade(col, alpha):
    """Même couleur, autre opacité (0-255)."""
    return col[:3] + (alpha,)


def stamp(img, rows, ox, oy, colors):
    """Motif en caractères posé sur l'image ; colors associe chaque caractère à une couleur (alpha = mélange)."""
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in colors:
                put_px(img, ox + x, oy + y, colors[ch])


def bevel(img, x, y, w, h, light, mid, dark):
    """Plaque biseautée : arêtes haute et gauche éclairées, basse et droite dans l'ombre."""
    fill_rect(img, x, y, w, h, mid)
    fill_rect(img, x + w - 1, y, 1, h, dark)
    fill_rect(img, x, y + h - 1, w, 1, dark)
    fill_rect(img, x, y, w, 1, light)
    fill_rect(img, x, y, 1, h, light)


# --- Masques : voie guidée, second sol, eau --------------------------------------

def ring(x, y, mask, cut, inner):
    """Rang du pixel depuis le bord fermé le plus proche (0 = bord, négatif = hors de l'angle coupé).

    inner : dessine aussi l'angle rentrant entre deux côtés ouverts, que le masque ne décrit pas."""
    a = (y, 31 - x, 31 - y, x)
    closed = [bool(mask >> i & 1) for i in range(4)]
    d = min((a[i] for i in range(4) if closed[i]), default=FAR)
    for i in range(4):
        j = (i + 1) % 4
        if closed[i] and closed[j]:
            d = min(d, a[i] + a[j] - cut)
        elif inner and not closed[i] and not closed[j]:
            d = min(d, max(a[i], a[j]))
    return d


def edged_tile(mask, style):
    """Revêtement posé sur le sol de base, bordé du côté fermé par des anneaux de couleur (alpha = mélange)."""
    rings = style["rings"]

    def px(x, y):
        d = ring(x, y, mask, style["cut"], style["inner"])
        if d < 0:
            return style["ground"]
        if d < style["lip"] < ring(x, y, mask, style["cut"], False):
            d = style["lip"]  # angle rentrant : le trait va jusqu'au coin de la case
        base = style["ground"] if d < style["lip"] else style["surface"](x, y, mask)
        if d >= len(rings):
            return base
        col = rings[d](x, y) if callable(rings[d]) else rings[d]
        return lerp_color(base, fade(col, 255), col[3] / 255)

    return paint(px)


def studded(line, stud):
    """Anneau lumineux ponctué d'une diode toutes les 16 px, quelle que soit l'orientation du bord."""
    return lambda x, y: stud if x % 16 in (7, 8) or y % 16 in (7, 8) else line


def water_tile(mask, frame, style):
    """Eau en contrebas : margelle sur les bords fermés, paroi visible au nord, ombre portée au nord et à l'ouest."""
    curb, depth = style["curb"], style["depth"]
    n = len(curb)

    def px(x, y):
        a = (y, 31 - x, 31 - y, x)
        rank = min((a[i] for i in range(4) if mask >> i & 1), default=FAR)
        if rank < n:
            return curb[rank]
        if mask & N and y < n + depth:
            return style["face"](x, y - n, mask, frame)
        col = style["surface"](x, y, mask, frame)
        north = 0.6 - (y - n - depth) * 0.15 if mask & N else 0
        west = 0.6 - (x - n) * 0.15 if mask & W else 0
        return lerp_color(col, INK, max(north, west)) if max(north, west) > 0 else col

    return paint(px)


RIPPLES = ((3, 8, 6), (17, 5, 10), (22, 18, 6), (8, 20, 9), (25, 27, 5), (2, 29, 5))  # rides : x, y, longueur


def ripples(x, y, frame, tones):
    """Rides courtes d'une eau calme, déplacées d'un pixel d'une image à l'autre ; None ailleurs."""
    for rx, ry, length in RIPPLES:
        along = x - rx - (frame == 1)
        if y == ry + (frame == 2) and 0 <= along < length:
            return tones[4 if length > 7 and 2 < along < length - 3 else 3]
    return None


# --- Parasites : même signature dans tous les thèmes -----------------------------

CABLES = (  # pied x, pied y, hauteur, crosse ; dessinés du fond vers l'avant
    (2, 13, 10, 3), (9, 12, 8, 2), (16, 13, 11, 3), (24, 12, 9, 3),
    (6, 22, 11, 3), (13, 22, 9, 2), (19, 23, 12, 3), (25, 22, 10, 2),
    (1, 31, 9, 2), (9, 31, 12, 3), (17, 31, 10, 3), (24, 31, 11, 3),
)
DASHES = (((5, 7, 4), (21, 26, 5)), ((22, 15, 5), (6, 29, 4)))  # éclats par variante : x, y, largeur
CORRUPT = lerp_color(VIOLET[0], MAGENTA[0], 0.5)


def parasite_base(ground):
    """Sol corrompu : pourpre par blocs de 4×2 px (bord de zone déchiqueté), lignes de balayage, blocs figés."""
    src = ground.load()

    def px(x, y):
        col = src[x, y]
        col = lerp_color(col, NIGHT[0], max(0.0, sum(col[:3]) / 765 - 0.25) * 1.6)  # un sol clair s'éteint sous les parasites
        if noise(x // 4 * 4, y // 2 * 2, 8, 4, 71) < 0.27:
            return lerp_color(col, CORRUPT, 0.25)
        dead = hash2d(x // 4, y // 2, 73) % 29
        if dead < 3:
            return lerp_color(CORRUPT, (VIOLET[1], MAGENTA[1], CYAN[0])[dead], 0.55)
        return lerp_color(col, CORRUPT, 0.9 if y % 4 < 2 else 0.68)

    return paint(px)


def parasite_overlay(variant):
    """Câbles vivants dressés comme des herbes, crosse et bout lumineux ; éclats horizontaux cyan-blanc-magenta."""
    img = Image.new("RGBA", (TILE, TILE), CLEAR)
    for i, (x0, y0, height, hook) in enumerate(CABLES):
        x0 += variant * 2
        height += (i * 2 + variant * 3) % 4 - 2
        tones = MAGENTA if (i * 3 + variant * 4) % 8 < 3 else CYAN
        path = [(x0 + (k > height * 0.6), y0 - k) for k in range(height)]
        path += [(path[-1][0] + 1 + k, y0 - height + (k == hook - 1)) for k in range(hook)]
        for x, y in path:
            put_px(img, x + 1, y, INK)
            put_px(img, x, y + 1, INK)
        for k, (x, y) in enumerate(path):
            put_px(img, x, y, VIOLET[0 if k < 2 else 1 if k < height * 0.6 else 2])
        tx, ty = path[-1][0], path[-1][1] + 1
        fill_ellipse(img, tx + 0.5, ty + 0.5, 2.6, 2.6, fade(tones[2], 80))
        fill_rect(img, tx, ty, 1, 2, tones[3])
        put_px(img, tx, ty, tones[4])
    for x, y, w in DASHES[variant]:
        fill_rect(img, x, y, w, 1, VIOLET[4])
        fill_rect(img, x - 2, y, 2, 1, CYAN[2])
        fill_rect(img, x + w, y, 2, 1, MAGENTA[2])
        fill_rect(img, x + 1, y + 1, w + 2, 1, fade(MAGENTA[1], 150))
    return img


# --- Panneau : terminal d'information, commun à tous les thèmes ------------------

def terminal(ground, screen):
    """Borne d'information sur pied : écran « i » incliné, lueur au sol."""
    img = ground.copy()
    tint_near(img, 16, 26, 13, screen[1], 0.55)
    fill_ellipse(img, 17, 28, 9, 2.6, SHADOW)
    s = Image.new("RGBA", (TILE, TILE), CLEAR)
    bevel(s, 11, 26, 10, 3, STEEL[2], STEEL[1], STEEL[0])
    bevel(s, 14, 19, 4, 8, STEEL[3], STEEL[2], STEEL[0])
    bevel(s, 5, 4, 22, 16, STEEL[4], STEEL[2], STEEL[1])
    fill_rect(s, 7, 6, 18, 12, screen[0])
    for y in range(6, 18, 2):
        fill_rect(s, 7, y, 18, 1, lerp_color(screen[0], screen[1], 0.35))
    fill_rect(s, 7, 6, 18, 1, INK)
    stamp(s, (".##.", ".##.", "....", "###.", ".##.", ".##.", ".##.", "####"), 9, 8, {"#": screen[4]})
    for y, w in ((8, 9), (10, 6), (13, 8), (15, 5)):
        fill_rect(s, 15, y, w, 1, screen[2 + (y == 8)])
    for i in range(5):
        put_px(s, 20 + i, 11 - i, fade(WHITE, 45))
    img.alpha_composite(add_outline(s, INK))
    return img


# --- Quai : port à conteneurs, béton mouillé, ambre ------------------------------

WET = ramp("#1a1f34 #20263d #262c45 #2d3450 #3d4870")
BRICK = ramp("#2e1424 #5a2830 #87403a #b05a40 #dc8a54")  # conteneur rouille
TEAL = ramp("#0a1a2e #12364b #1b5264 #2b7581 #62b0b0")  # conteneur bleu-vert
RIB = (0, 3, 2, 2, 2, 2, 1, 0)  # relief d'une nervure de tôle : creux aux deux bords
DIGITS = {
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "..##.", ".#...", "#....", "#####"),
    "6": ("..##.", ".#...", "#....", "####.", "#...#", "#...#", ".###."),
}


def quai_ground(variant):
    """Béton mouillé en dalles de 64×32 px : les variantes paires, en damier dans le moteur, portent le joint gauche."""
    glints = ((21, 7, 6), (6, 21, 5), (12, 12, 7), (19, 25, 5))[variant]  # x, y, longueur
    joint = lerp_color(WET[0], WET[2], 0.3)

    def px(x, y):
        if y == 0 or (x == 0 and variant % 2 == 0):
            return joint
        gx, gy, w = glints
        if (y == gy and gx <= x < gx + w) or (y == gy + 2 and gx + 3 <= x < gx + w + 2):
            return WET[4]
        n = patches(x, y, variant, 90)
        return WET[1] if n < 0.4 else WET[3] if n > 0.66 else WET[2]

    return paint(px)


def puddle(img, blobs, columns, tones):
    """Film d'eau : ellipses réunies, bord lointain sombre, bord proche brillant, néons renversés.

    tones = (bord lointain, eau, éclat du bord proche)."""
    for shift, col in ((-1, tones[0]), (1, tones[2]), (0, tones[1])):
        for cx, cy, rx, ry in blobs:
            fill_ellipse(img, cx, cy + shift, rx, ry, col)
    px = img.load()
    for y in range(TILE):
        for x in range(TILE):
            if px[x, y] == tones[1]:
                px[x, y] = reflections(x, y, 0, columns) or tones[1]


def quai_puddle(img):
    """Flaque où se renversent une enseigne cyan et une magenta."""
    puddle(img, ((14, 18, 11, 5.5), (22, 15, 7, 4.5), (8, 21, 6, 3.5)),
           ((20, 11, 21, 3, CYAN), (10, 14, 23, 2.4, MAGENTA)), (WET[0], lerp_color(WET[3], NIGHT[3], 0.45), STEEL[2]))


def quai_cable(img):
    """Rouleau de câble abandonné, prise orange encore sous tension."""
    fill_ellipse(img, 14, 18, 11, 7, fade(INK, 130))
    for rx, ry in ((9.5, 6), (6.2, 3.7), (3, 1.4)):
        for i in range(72):
            a = i * math.tau / 72
            x, y = round(13.5 + math.cos(a) * rx), round(15.5 + math.sin(a) * ry)
            put_px(img, x, y + 1, INK)
            put_px(img, x, y, NIGHT[4] if math.pi < a < 1.75 * math.pi else NIGHT[3] if a > math.pi / 2 else NIGHT[2])
    draw_line_px(img, 21, 20, 25, 24, INK, 2)
    draw_line_px(img, 21, 19, 25, 23, NIGHT[3])
    bevel(img, 24, 22, 5, 4, ORANGE[3], ORANGE[2], ORANGE[0])
    fill_rect(img, 29, 23, 2, 1, STEEL[5])
    fill_rect(img, 29, 25, 2, 1, STEEL[3])


def quai_drain(img):
    """Caniveau : grille à fentes verticales, rouille aux extrémités."""
    fill_rect(img, 4, 12, 25, 10, WET[0])
    bevel(img, 4, 12, 24, 9, STEEL[2], STEEL[1], INK)
    for x in range(6, 26, 3):
        fill_rect(img, x, 14, 2, 5, INK)
        put_px(img, x + 1, 18, STEEL[2])
    for x, w in ((4, 3), (24, 2)):
        fill_rect(img, x, 19, w, 1, RUST[1])
        fill_rect(img, x, 20, w + 2, 1, RUST[0])


PARCEL = (
    "..############..",
    ".#aaaaattaaaaa#.",
    "#aaaaaattaaaaaa#",
    "#bbbbbbTTbbbbbb#",
    "#bbbbbbTTvbbbvb#",
    "#bbbbbbTTbvbvbb#",
    "#bbbbbbTTbbvbbb#",
    "#cccccTTccccccc#",
    ".##############.",
)


def quai_parcel(img):
    """Colis VITE abandonné au bout de deux traces de pneus."""
    for y in range(3, 30):
        for lane in (2, 22):
            x = lane + round(3 * math.sin(y * 0.11))
            if y % 4:
                fill_rect(img, x, y, 5, 1, WET[0])
    fill_ellipse(img, 17, 20, 9.5, 3.5, fade(INK, 150))
    stamp(img, PARCEL, 8, 11, {"#": INK, "a": lerp_color(RUST[3], GOLD[3], 0.35), "b": lerp_color(RUST[2], GOLD[1], 0.4),
                               "c": RUST[1], "t": ORANGE[3], "T": ORANGE[2], "v": INK})


def quai_asphalt(x, y, mask):
    """Asphalte clair ; tirets de peinture usée au milieu des tronçons droits."""
    along, across = (x, y) if mask == N | S else (y, x)
    if mask in (N | S, E | W) and across in (15, 16) and 8 <= along < 24 and hash2d(x, y, 9) % 7:
        return STEEL[3]
    n = noise(x, y, 8, 8, 5)
    if n < 0.32:
        return lerp_color(CONCRETE[3], CONCRETE[2], 0.4)
    return lerp_color(CONCRETE[3], CONCRETE[4], 0.35) if n > 0.68 else CONCRETE[3]


def swell(x, y, frame, lanes=5):
    """Houle périodique (-1..1) : longues crêtes horizontales qui dérivent et bouclent en trois images."""
    phase = frame * math.tau / 3
    u, v = x * math.tau / TILE, y * math.tau / TILE
    return 0.66 * math.sin(lanes * v + 1.1 * math.sin(u + phase) + phase) + 0.34 * math.sin(2 * u + 2 * v - phase)


def reflections(x, y, frame, columns):
    """Néons renversés dans l'eau, hachés par les vagues ; columns = (x, y haut, y bas, demi-largeur, tons)."""
    for cx, top, bottom, half, tones in columns:
        if not top <= y <= bottom or (y - top + frame) % 3 == 2:
            continue
        t = (y - top) / (bottom - top)
        reach = half * (1 - 0.55 * t)
        off = abs(x - cx - round(1.2 * math.sin((y + frame) * 1.3)))
        if off <= reach:
            return tones[2] if off < reach - 0.8 and t < 0.7 else tones[1]
    return None


DEEP = ramp("#0a0b1e #0f1128 #171a3a #232a58")


def harbor(x, y, mask, frame):
    """Eau noire du port ; les néons du quai ne s'y renversent que sous la paroi, le large reste calme."""
    if mask & N:
        glow = reflections(x, y, frame, ((6, 13, 27, 2.6, CYAN), (24, 13, 24, 2, MAGENTA)))
        if glow:
            return lerp_color(glow, DEEP[1], (y - 13) / 22)
    h = swell(x, y, frame)
    if h > 0.8 and (x // 16, y // 8) in ((0, 1), (1, 3)):
        return lerp_color((CYAN if y < 16 else MAGENTA)[1], DEEP[2], 0.35)
    return DEEP[0] if h < -0.35 else DEEP[1] if h < 0.45 else DEEP[2] if h < 0.74 else DEEP[3]


def quay_face(x, y, mask, frame):
    """Paroi du quai : béton suintant, pneu de défense accroché au milieu de la case."""
    d = math.hypot((x - 15.5) / 6.4, (y - 4.0) / 4.9)
    if d < 1.0:
        lit = x + y * 1.5 < 17
        return INK if d < 0.38 or d > 0.84 else NIGHT[4] if lit and d > 0.62 else NIGHT[2] if lit else NIGHT[1]
    if y >= 8:
        return CYAN[1] if (x + frame * 3) % 11 < 4 else NIGHT[2]
    if y == 0:
        return CONCRETE[0]
    drip = hash2d(x, 0, 21) % 8
    return CONCRETE[1] if y > 5 or drip < 2 and y > 2 + drip else CONCRETE[2]


def quai_grating(x, y, mask):
    """Caillebotis : mailles de 8 px au-dessus du vide."""
    u, v = (x + 4) % 8, (y + 4) % 8
    if u < 5 and v < 5:
        return INK if v == 0 or u == 0 else NIGHT[0]
    if v == 5 or u == 5:
        return STEEL[2]
    return STEEL[1] if v == 6 or u == 6 else STEEL[0]


def corrugated(tones, drips):
    """Mur de tôle ondulée entre deux lisses horizontales ; les creux tombent sur les bords de case."""
    def px(x, y):
        if y < 5:
            return tones[4 - y]
        if y >= 26:
            return tones[(0, 3, 2, 2, 1, 0)[y - 26]]
        col = tones[RIB[x % 8]]
        step = y + x // 8 * 3 % 5
        if step < 11:
            col = lerp_color(col, tones[4], 0.10)
        elif step > 21:
            col = lerp_color(col, tones[0], 0.28)
        return col

    img = paint(px)
    for x, y, h in drips:
        fill_rect(img, x, y, 1, h, fade(tones[0], 130))
    return img


def lit_grille(img, x, y, w, h, tones):
    """Grille d'aération éclairée de l'intérieur, lueur sur la tôle."""
    tint_near(img, x + w / 2, y + h / 2, max(w, h) * 0.85, tones[2], 0.5)
    fill_rect(img, x - 2, y - 2, w + 4, h + 4, INK)
    bevel(img, x - 1, y - 1, w + 2, h + 2, STEEL[3], STEEL[2], STEEL[1])
    for yy in range(h):
        for xx in range(w):
            k = abs(xx - w / 2 + 0.5) / (w / 2) + (yy / h) * 0.4
            put_px(img, x + xx, y + yy, tones[0] if yy % 3 == 2 else tones[4 if k < 0.35 else 3 if k < 0.8 else 2])


def quai_wall(window, upper):
    """Étage haut : conteneur rouille, numéroté sous sa grille ; étage bas : conteneur bleu-vert posé au sol."""
    if upper:
        img = corrugated(BRICK, ((5, 6, 9), (13, 6, 5), (27, 6, 12), (20, 18, 7)))
        if window:
            lit_grille(img, 9, 8, 14, 5, CYAN)
            for i, digit in enumerate("612"):
                stamp(img, DIGITS[digit], 7 + i * 6, 17, {"#": fade(STEEL[5], 200)})
        return img
    img = corrugated(TEAL, ((3, 6, 7), (19, 6, 4), (29, 14, 9)))
    if window:
        lit_grille(img, 7, 9, 18, 11, GOLD)
    for x in (6, 20):
        fill_rect(img, x, 28, 6, 2, INK)
    return img


def quai_roof(col, upper):
    """Dessus de conteneur : nervures plus claires que le mur, arêtes mouillées, longerons et coins renforcés."""
    tones = [BRICK[1], lerp_color(BRICK[1], BRICK[2], 0.7), lerp_color(BRICK[2], BRICK[3], 0.45),
             lerp_color(BRICK[3], BRICK[4], 0.3), BRICK[4]]

    def px(x, y):
        a = (y if upper else FAR, x if col == 0 else FAR, 31 - x if col == 2 else FAR)
        d = min(a)
        if d < 5:
            return (INK, tones[1 if d == a[2] else 4], tones[2 if d == a[2] else 3], tones[2], BRICK[0])[d]
        rib = x % 8
        if rib == 1 and noise(x // 8 * 8, y, 8, 4, 61) > 0.62:
            return BRICK[4]
        if 1 < rib < 7 and noise(x, y, 8, 8, 67) > 0.76:
            return lerp_color(tones[RIB[rib]], BRICK[1], 0.45)
        return tones[RIB[rib]]

    img = paint(px)
    if col in (0, 2):
        x, y = (1, 25)[col == 2], (26, 1)[upper]
        bevel(img, x, y, 6, 5 + upper, BRICK[4], tones[3], BRICK[1])
        fill_rect(img, x + 2, y + 2, 2, 2, INK)
    if col == 3:
        turbine(img, 16.5, 13)
    return img


def turbine(img, cx, cy):
    """Extracteur éolien : dôme à pales verticales sur son socle."""
    fill_ellipse(img, cx + 3, cy + 8, 9, 4, fade(INK, 120))
    s = Image.new("RGBA", img.size, CLEAR)
    bevel(s, int(cx - 5), int(cy + 4), 11, 5, STEEL[3], STEEL[2], STEEL[0])
    for y in range(int(cy - 7), int(cy + 7)):
        for x in range(int(cx - 8), int(cx + 9)):
            dx, dy = (x + 0.5 - cx) / 7.5, (y + 0.5 - cy) / 6.5
            if dx * dx + dy * dy > 1:
                continue
            blade = math.asin(max(-1.0, min(1.0, dx / math.sqrt(max(0.05, 1 - dy * dy)))))
            lit = 3 - int((dx + dy * 0.6 + 1) * 1.4)
            put_px(s, x, y, STEEL[max(0, min(5, lit + (2 if int(blade * 4 + 20) % 2 else 0)))])
    fill_rect(s, int(cx - 1), int(cy - 7), 3, 1, STEEL[5])
    img.alpha_composite(add_outline(s, INK))


def quai_door():
    """Porte de conteneur : portique d'acier, deux vantaux à barres de verrouillage, réglette et lecteur allumés."""
    img = Image.new("RGBA", (TILE, TILE), INK)
    bevel(img, 1, 0, 30, 32, STEEL[3], STEEL[1], STEEL[0])
    fill_rect(img, 6, 3, 20, 29, INK)
    for x in (7, 16):
        bevel(img, x, 8, 9, 22, STEEL[4], STEEL[2], STEEL[1])
        for y in (13, 24):
            fill_rect(img, x + 1, y, 7, 1, STEEL[1])
        fill_rect(img, x + 4, 7, 1, 23, STEEL[5])
        fill_rect(img, x + 5, 8, 1, 22, STEEL[0])
        fill_rect(img, x + 2, 18, 5, 1, ORANGE[3])
        fill_rect(img, x + 2, 19, 5, 1, ORANGE[1])
    tint_near(img, 16, 5, 13, GOLD[2], 0.5)
    fill_rect(img, 7, 4, 18, 2, GOLD[4])
    fill_rect(img, 7, 6, 18, 1, GOLD[2])
    for x in range(6, 26):
        fill_rect(img, x, 30, 1, 2, GOLD[2] if x // 3 % 2 else INK)
    bevel(img, 2, 9, 3, 7, STEEL[4], INK, INK)
    fill_rect(img, 3, 10, 1, 2, GREEN[2])
    return img


# --- Quai : obstacles hauts ---

def tree_canvas(shadow_rx, shadow_ry, cy):
    """Image 48×56 vide avec ombre portée ; le socle tient dans 28×14 px centrés en bas."""
    img = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    fill_ellipse(img, 25, cy, shadow_rx, shadow_ry, SHADOW)
    return img


def container_end(img, y, h, tones):
    """Face d'un conteneur vue des portes : cadre, coins renforcés, quatre barres, étiquette et diode rouge."""
    fill_rect(img, 8, y, 32, h, INK)
    bevel(img, 9, y + 1, 30, h - 2, tones[4], tones[2], tones[1])
    fill_rect(img, 11, y + 3, 26, h - 6, tones[0])
    for x in (12, 24):
        for k in range(12):
            fill_rect(img, x + k, y + 4, 1, h - 8, tones[(3, 2, 2, 2, 1, 2, 3, 2, 2, 2, 1, 1)[k]])
        for bar in (x + 3, x + 8):
            fill_rect(img, bar, y + 3, 1, h - 6, STEEL[4])
            fill_rect(img, bar + 1, y + 3, 1, h - 6, tones[0])
            fill_rect(img, bar - 1, y + h // 2 + 1, 4, 1, STEEL[5])
            fill_rect(img, bar - 1, y + h // 2 + 2, 4, 1, tones[0])
    for x in (9, 36):
        for yy in (y + 1, y + h - 4):
            bevel(img, x, yy, 3, 3, tones[4], tones[3], tones[0])
    fill_rect(img, 29, y + 5, 3, 4, STEEL[5])
    fill_rect(img, 29, y + 7, 3, 1, STEEL[2])
    fill_rect(img, 34, y + h // 2, 1, 2, RED[2])


def container_stack():
    """Deux conteneurs empilés vus de face, larges de 32 px exactement : la répétition forme une muraille."""
    img = tree_canvas(16, 3, 51)
    s = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    fill_rect(s, 8, 2, 32, 8, INK)
    for x in range(9, 39):
        fill_rect(s, x, 3, 1, 6, lerp_color(TEAL[3], TEAL[4], 0.35) if (x - 9) % 5 < 3 else TEAL[2])
    fill_rect(s, 9, 3, 30, 1, TEAL[4])
    container_end(s, 9, 21, TEAL)
    container_end(s, 30, 22, BRICK)
    img.alpha_composite(s)
    return img


WOOD = ramp("#3a2433 #5e3b3c #8a5a48 #b98258 #dcae78")
DRUM = (4, 2, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 4)  # retrait de chaque rangée du fût


def drum(x, y, tones):
    """Fût de 14×20 px : flanc cylindrique à deux cerclages, couvercle en creux et sa bonde."""
    s = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    for row, inset in enumerate(DRUM):
        for k in range(inset, 14 - inset):
            tone = (1, 2, 3, 3, 2, 2, 2, 2, 1, 1, 1, 1, 0, 0)[k]
            tone += (row in (8, 13)) - (row in (9, 14))
            put_px(s, x + k, y + row, tones[max(0, min(3, tone))])
    for row, inset in enumerate((4, 2, 1, 1, 2, 4)):
        fill_rect(s, x + inset, y + row, 14 - 2 * inset, 1, tones[3] if row < 3 else tones[2])
    for row, inset in ((1, 4), (2, 2), (3, 2), (4, 4)):
        fill_rect(s, x + inset, y + row, 14 - 2 * inset, 1, tones[0] if row == 1 else tones[1])
    fill_rect(s, x + 8, y + 3, 2, 1, INK)
    return add_outline(s, INK)


def reel(cx, y):
    """Touret posé à plat : spires de câble serrées entre deux joues de bois."""
    s = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    fill_ellipse(s, cx, y + 23, 12, 4.8, WOOD[0])
    fill_ellipse(s, cx, y + 21, 12, 4.8, WOOD[2])
    fill_ellipse(s, cx + 1, y + 21.5, 11, 4, WOOD[1])
    for x in range(-9, 9):
        bow = round(3.4 * math.sqrt(1 - ((x + 0.5) / 9.2) ** 2))
        for k in range(14):
            tone = (2, 1, 0)[k % 3] + (-7 < x < -2) - (x > 4)
            put_px(s, cx + x, y + 5 + k + bow, VIOLET[max(0, tone)] if k % 3 < 2 or x < 6 else INK)
    fill_ellipse(s, cx, y + 6.5, 12, 4.8, WOOD[0])
    fill_ellipse(s, cx, y + 4.8, 12, 4.8, WOOD[4])
    fill_ellipse(s, cx + 0.8, y + 5.2, 11.2, 4.3, WOOD[3])
    top = s.load()
    for yy in range(TREE_H):
        for x in range(TREE_W):
            if top[x, yy] == WOOD[3] and (x - cx) % 6 == 0:
                top[x, yy] = WOOD[1]
            elif top[x, yy] == WOOD[3] and x > cx + 4:
                top[x, yy] = WOOD[2]
    fill_ellipse(s, cx, y + 4.8, 3.4, 1.9, WOOD[1])
    fill_ellipse(s, cx, y + 5.2, 2.6, 1.3, INK)
    return add_outline(s, INK)


def drums_and_reel():
    """Fûts empilés derrière un touret de câble."""
    img = tree_canvas(17, 4, 50)
    img.alpha_composite(drum(28, 28, (TEAL[1], TEAL[2], TEAL[3], TEAL[4])))
    img.alpha_composite(drum(27, 11, RUST))
    stamp(img, ("..o..", ".o#o.", "oo#oo", ".ooo.", "..o.."), 31, 20, {"o": GOLD[2], "#": INK})
    img.alpha_composite(reel(18, 24))
    return img


def floodlight():
    """Projecteur de chantier : quatre lampes sur mât, bloc de lest rayé."""
    img = tree_canvas(15, 4, 50)
    s = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    bevel(s, 13, 39, 22, 12, CONCRETE[4], CONCRETE[3], CONCRETE[1])
    for x in range(14, 34):
        for y in range(44, 48):
            put_px(s, x, y, GOLD[2] if (x + y) % 8 < 4 else INK)
    bevel(s, 19, 36, 10, 4, STEEL[4], STEEL[2], STEEL[0])
    for x, col in ((22, STEEL[4]), (23, STEEL[3]), (24, STEEL[1]), (25, STEEL[0])):
        fill_rect(s, x, 16, 1, 21, col)
    bevel(s, 21, 18, 6, 3, STEEL[4], STEEL[2], STEEL[0])
    bevel(s, 21, 29, 6, 2, STEEL[4], STEEL[2], STEEL[0])
    draw_line_px(s, 27, 17, 29, 26, INK)
    draw_line_px(s, 29, 26, 27, 37, INK)
    bevel(s, 11, 1, 26, 17, STEEL[3], STEEL[1], STEEL[0])
    for x, y, lit in ((13, 3, True), (25, 3, False), (13, 10, False), (25, 10, True)):
        fill_rect(s, x, y, 10, 6, GOLD[2] if lit else INK)
        fill_rect(s, x + 1, y + 1, 8, 4, GOLD[4] if lit else NIGHT[1])
        if lit:
            fill_rect(s, x + 2, y + 2, 5, 2, WHITE)
        else:
            draw_line_px(s, x + 2, y + 4, x + 5, y + 1, NIGHT[3])
    img.alpha_composite(add_outline(s, INK))
    glow_on_empty(img, 24, 10, 24, 17, GOLD[2], 90)
    return img


# --- Néons : rue commerçante, pavés violets, façades prune, cyan et magenta ------

PAVE = ramp("#141330 #1b1a3b #222148 #2b2a57 #423f7e")
FACADE = ramp("#17142f #282249 #3a3165 #50458a #7d6fc2")
SLAB = ramp("#2a3059 #3b4478 #485292 #5a66ab")  # dalles de la voie guidée
KERB = ramp("#3a3759 #55527a #676491 #7f7cab #a9a6d0")  # trottoir gris-mauve


def cobble(x, y):
    """Pavé sous le pixel : (numéro, écart au joint, vecteur depuis son centre) ; motif périodique sur une case."""
    near = []
    for j in range(-1, 5):
        for i in range(-1, 5):
            n = hash2d(i % 4, j % 4, 103)
            cx = i * 8 + (j % 2) * 4 + 2 + n % 5 * 0.7
            cy = j * 8 + 3 + n // 8 % 5 * 0.6
            near.append((math.hypot(x + 0.5 - cx, (y + 0.5 - cy) * 1.1), j % 4 * 4 + i % 4, x + 0.5 - cx, y + 0.5 - cy))
    near.sort()
    return near[0][1], near[1][0] - near[0][0], near[0][2], near[0][3]


def neons_ground(variant):
    """Pavés bombés et mouillés ; leur arête haute accroche un néon magenta, cyan ou rien selon la variante."""
    cx, cy, neon = ((10, 12, MAGENTA), (21, 19, CYAN), (17, 10, PAVE), (13, 21, MAGENTA))[variant]

    def px(x, y):
        stone, gap, dx, dy = cobble(x, y)
        if gap < 1.3:
            return PAVE[0]
        tone = PAVE[(1, 2, 2, 1, 2)[hash2d(stone, 0, 107) % 5]]
        if dy < -1.2 and dx < 1.5 and gap < 4.6:
            wet = max(0.0, 1 - math.hypot(x - cx, y - cy) / 9)
            return lerp_color(PAVE[3], neon[1], wet * 0.75)
        return lerp_color(tone, PAVE[0], 0.35) if dy > 1.6 and gap < 3.4 else tone

    return paint(px)


def neons_puddle(img):
    """Flaque violette sous les enseignes."""
    puddle(img, ((16, 16, 13, 6), (9, 20, 7, 4.5), (24, 13, 6, 4)),
           ((11, 11, 24, 3.4, MAGENTA), (22, 10, 20, 3, CYAN)), (PAVE[0], PAVE[3], FACADE[4]))


def neons_manhole(img):
    """Plaque d'égout en fonte, vapeur cyan qui filtre par le bord."""
    fill_ellipse(img, 16, 18, 12, 7.4, fade(CYAN[1], 120))
    fill_ellipse(img, 16, 17.5, 11, 6.6, CYAN[2])
    fill_ellipse(img, 16, 16.8, 11, 6.4, INK)
    fill_ellipse(img, 16, 16, 10.4, 6, STEEL[2])
    fill_ellipse(img, 16.3, 16.4, 9.4, 5.2, STEEL[1])
    for y in range(12, 21, 2):
        for x in range(8 + y // 2 % 2 * 2, 25, 4):
            if ((x - 16) / 8.4) ** 2 + ((y - 16.4) / 4.4) ** 2 < 1:
                fill_rect(img, x, y, 2, 1, STEEL[3])
                fill_rect(img, x, y + 1, 2, 1, STEEL[0])


def paper(img, x, y, w, h, lean, col, lines):
    """Papier mouillé collé au sol : parallélogramme ombré ; lines = (décalage x, y, largeur, couleur)."""
    for dx, dy, tone in ((1, 1, INK), (0, 0, col)):
        corners = ((x, y), (x + w, y - lean), (x + w + 2, y + h - lean), (x + 2, y + h))
        poly(img, [(cx + dx, cy + dy) for cx, cy in corners], tone)
    for lx, ly, lw, tone in lines:
        fill_rect(img, x + lx, y + ly, lw, 1, tone)


def neons_flyers(img):
    """Prospectus AUBE+ détrempés."""
    paper(img, 5, 10, 10, 9, 2, lerp_color(GOLD[4], PAVE[3], 0.22),
          ((4, 1, 5, GOLD[2]), (3, 2, 7, GOLD[2]), (3, 3, 7, GOLD[2]), (3, 5, 7, GOLD[1]), (4, 7, 5, GOLD[1])))
    paper(img, 17, 18, 9, 8, -1, lerp_color(STEEL[4], PAVE[3], 0.22),
          ((3, 3, 6, STEEL[2]), (3, 5, 4, STEEL[2]), (4, 7, 6, STEEL[2])))


def neons_cables(img):
    """Deux câbles posés en travers de la rue sous leur passe-câble jaune et noir."""
    for dy, tones in ((0, MAGENTA), (5, CYAN)):
        for x in range(2, 30):
            y = 12 + dy + round(2.4 * math.sin(x * 0.27 + dy))
            put_px(img, x, y + 2, PAVE[0])
            put_px(img, x, y + 1, tones[0])
            put_px(img, x, y, tones[1] if x % 7 else tones[2])
    bevel(img, 12, 8, 8, 15, STEEL[1], INK, INK)
    for y in range(9, 22):
        for x in range(13, 19):
            if (x + y) % 6 < 3:
                put_px(img, x, y, GOLD[2] if x < 17 else GOLD[1])


def neons_slabs(x, y, mask):
    """Grandes dalles lisses de 16 px, biseau discret, éclat mouillé."""
    u, v = x % 16, y % 16
    if u == 0 or v == 0:
        return SLAB[0]
    if u == 1 or v == 1:
        return SLAB[3] if u + v < 14 else SLAB[2]
    return SLAB[2] if x // 16 != y // 16 and 9 <= u + v <= 11 and v > 3 else SLAB[1]


CANAL = ramp("#0d0b26 #131136 #1f1b50 #312b74")


def canal(x, y, mask, frame):
    """Canal violet : enseignes renversées sur toute la hauteur, plus vives au pied de la rive nord."""
    glow = reflections(x, y, frame, ((8, 12, 30, 4.4, MAGENTA), (24, 12, 25, 3, CYAN))) if mask & N else None
    if glow:
        return lerp_color(glow, CANAL[1], (y - 12) / 26)
    h = swell(x, y, frame, 4)
    if h > 0.78 and (x // 16, y // 8) in ((0, 1), (1, 3)):
        return lerp_color((MAGENTA if y < 16 else CYAN)[1], CANAL[2], 0.25)
    return CANAL[0] if h < -0.35 else CANAL[1] if h < 0.45 else CANAL[2] if h < 0.74 else CANAL[3]


def canal_face(x, y, mask, frame):
    """Rive de pierre soulignée d'un tube magenta."""
    if y == 0:
        return FACADE[0]
    if y == 2:
        return MAGENTA[3]
    if y in (1, 3):
        return MAGENTA[1]
    if y >= 8:
        return MAGENTA[1] if (x + frame * 3) % 11 < 5 else CANAL[3]
    return FACADE[1] if y == 6 or (x + (y > 6) * 8) % 16 == 0 else lerp_color(FACADE[2], MAGENTA[1], 0.25 if y == 4 else 0.0)


def sidewalk(x, y, mask):
    """Trottoir clair : dalles de 16×16 gris-mauve, joints nets, usure légère."""
    u, v = x % 16, y % 16
    if u == 15 or v == 15:
        return KERB[0]
    base = lerp_color(KERB[1], KERB[2], 0.15 if hash2d(x // 16, y // 16, 113) % 4 == 0 else 0.4)
    if (u == 0 or v == 0) and u + v < 11:
        return KERB[2]
    return lerp_color(base, KERB[0], 0.3) if noise(x, y, 8, 4, 117) > 0.74 else base


def facade(top):
    """Mur prune en grands panneaux, arêtes verticales sombres aux bords de case."""
    def px(x, y):
        if x in (0, 31):
            return FACADE[0]
        if x == 1:
            return FACADE[3]
        if y < top:
            return None
        if (y - top) % 13 == 12:
            return FACADE[1]
        if (y - top) % 13 == 0:
            return FACADE[3]
        return lerp_color(FACADE[2], FACADE[1], 0.45) if x > 24 or hash2d(x // 3, y // 5, 121) % 7 == 0 else FACADE[2]

    img = Image.new("RGBA", (TILE, TILE), FACADE[2])
    img.alpha_composite(paint(px))
    return img


def lit_window(img, x, y, w, h, tones, blind):
    """Fenêtre allumée : cadre encre, dégradé en trois tons, store baissé ou croisillon, appui éclairé."""
    tint_near(img, x + w / 2, y + h / 2, max(w, h) * 0.95, tones[2], 0.4)
    fill_rect(img, x - 1, y - 1, w + 2, h + 2, INK)
    for yy in range(h):
        fill_rect(img, x, y + yy, w, 1, tones[3 if yy < h * 0.35 else 2 if yy < h * 0.8 else 1])
    fill_rect(img, x + 1, y + 1, 2, 2, tones[4])
    if blind:
        for yy in range(1, h // 2 + 1, 2):
            fill_rect(img, x, y + yy, w, 1, tones[1])
    else:
        fill_rect(img, x + w // 2, y, 1, h, tones[0])
        fill_rect(img, x, y + h // 2, w, 1, tones[0])
    fill_rect(img, x - 2, y + h + 1, w + 4, 1, FACADE[4])
    fill_rect(img, x - 2, y + h + 2, w + 4, 1, FACADE[0])


def neons_wall(window, upper):
    """Étage : corniche au tube magenta, fenêtres cyan ; rez-de-chaussée : vitrine ambre ou rideau de fer mal fermé."""
    img = facade(6 if upper else 0)
    if upper:
        for y, col in enumerate((FACADE[4], FACADE[3], FACADE[2], MAGENTA[3], MAGENTA[1])):
            fill_rect(img, 0, y, TILE, 1, col)
        fill_rect(img, 1, 5, 30, 2, lerp_color(FACADE[2], MAGENTA[1], 0.45))
        if window:
            lit_window(img, 6, 11, 8, 11, CYAN, True)
            lit_window(img, 18, 11, 8, 11, CYAN, False)
        else:
            lit_window(img, 5, 11, 8, 11, GOLD, False)
            bevel(img, 17, 13, 11, 9, STEEL[3], STEEL[1], STEEL[0])
            fill_ellipse(img, 21.5, 17.5, 3.6, 3.6, INK)
            fill_ellipse(img, 21.5, 17.5, 1.4, 1.4, STEEL[3])
            fill_rect(img, 26, 15, 1, 5, STEEL[0])
            fill_rect(img, 19, 22, 1, 6, FACADE[0])
        for y, col in ((28, FACADE[4]), (29, FACADE[3]), (30, FACADE[1]), (31, INK)):
            fill_rect(img, 0, y, TILE, 1, col)
        return img
    if window:
        fill_rect(img, 3, 2, 26, 23, INK)
        for y in range(6, 24):
            fill_rect(img, 4, y, 24, 1, GOLD[3 if y < 11 else 2 if y < 19 else 1])
        goods = ((6, 3, 7, RED[1]), (10, 2, 9, GREEN[1]), (13, 3, 6, GOLD[0]), (19, 2, 8, CYAN[1]), (22, 4, 6, MAGENTA[1]))
        for x, w, h, col in goods:
            fill_rect(img, x, 23 - h, w, h, col)
            fill_rect(img, x, 23 - h, 1, h, lerp_color(col, WHITE, 0.4))
        for x in range(3, 29):
            fill_rect(img, x, 2, 1, 4, (MAGENTA[2], VIOLET[4])[x // 4 % 2])
            fill_rect(img, x, 5, 1, 1, (MAGENTA[1], VIOLET[3])[x // 4 % 2])
        fill_rect(img, 17, 6, 1, 18, INK)
    else:
        tint_near(img, 16, 26, 12, GOLD[2], 0.4)
        bevel(img, 4, 2, 24, 23, INK, STEEL[1], INK)
        bevel(img, 4, 2, 24, 4, FACADE[4], FACADE[3], FACADE[0])
        for y in range(6, 21, 3):
            fill_rect(img, 5, y, 22, 1, STEEL[2])
            fill_rect(img, 5, y, 7, 1, STEEL[3])
            fill_rect(img, 5, y + 2, 22, 1, STEEL[0])
        bevel(img, 5, 19, 22, 3, STEEL[3], STEEL[2], STEEL[0])
        fill_rect(img, 14, 20, 4, 1, INK)
        fill_rect(img, 5, 22, 22, 1, GOLD[1])
        fill_rect(img, 5, 23, 22, 2, GOLD[3])
    fill_rect(img, 0, 27, TILE, 1, FACADE[4])
    fill_rect(img, 0, 28, TILE, 3, FACADE[1])
    fill_rect(img, 0, 31, TILE, 1, INK)
    return img


def neons_door():
    """Entrée d'immeuble encadrée d'un néon magenta, vitre éclairée, marche."""
    img = facade(0)
    fill_rect(img, 4, 1, 24, 31, INK)
    tint_near(img, 16, 14, 17, MAGENTA[2], 0.45)
    for x, y, w, h in ((5, 2, 22, 2), (5, 2, 2, 28), (25, 2, 2, 28)):
        fill_rect(img, x, y, w, h, MAGENTA[2])
    for x, y, w, h in ((6, 2, 20, 1), (5, 3, 1, 26), (26, 3, 1, 26)):
        fill_rect(img, x, y, w, h, MAGENTA[4])
    fill_rect(img, 8, 5, 16, 25, FACADE[1])
    for x in (9, 17):
        bevel(img, x, 6, 6, 22, CYAN[3], CYAN[1], CYAN[0])
        fill_rect(img, x + 1, 7, 4, 6, CYAN[2])
        draw_line_px(img, x + 1, 19, x + 4, 16, CYAN[3])
        draw_line_px(img, x + 1, 22, x + 4, 19, CYAN[2])
    fill_rect(img, 14, 17, 1, 4, WHITE)
    fill_rect(img, 17, 17, 1, 4, WHITE)
    fill_rect(img, 5, 30, 22, 1, FACADE[4])
    fill_rect(img, 5, 31, 22, 1, FACADE[2])
    return img


def neons_roof(col, upper):
    """Toit-terrasse : acrotère clair, étanchéité en lés, gaine technique, climatiseur."""
    floor = lerp_color(FACADE[2], FACADE[3], 0.25)

    def px(x, y):
        a = (y if upper else FAR, x if col == 0 else FAR, 31 - x if col == 2 else FAR)
        d = min(a)
        if d < 4:
            return (INK, FACADE[4], lerp_color(FACADE[4], WHITE, 0.25) if d == a[0] else FACADE[4], FACADE[3])[d]
        shaded = min(a[0], a[1]) < 8
        if upper and 23 <= y < 30 and 6 <= a[1] and 6 <= a[2]:  # une seule rangée : un toit profond ne la répète pas
            tube = (FACADE[4], STEEL[4], STEEL[3], STEEL[2], STEEL[1], FACADE[0], FACADE[0])[y - 23]
            return STEEL[0] if x % 16 == 8 and y < 28 else tube
        strip = (y + 9) // 16 % 2
        if y % 16 == 7 or x == (11, 27)[strip]:
            tone = FACADE[1]
        elif y % 16 == 8 or x == (12, 28)[strip]:
            tone = lerp_color(floor, FACADE[3], 0.5)
        else:
            tone = FACADE[2] if noise(x, y, 16, 4, 131) < 0.4 else floor
        return lerp_color(tone, FACADE[0], 0.55) if shaded else tone

    img = paint(px)
    if col == 3:
        aircon(img, 6, 7)
    return img


def aircon(img, x, y):
    """Groupe de climatisation à ventilateur, antenne à voyant rouge."""
    fill_ellipse(img, x + 12, y + 17, 12, 4, fade(INK, 130))
    s = Image.new("RGBA", img.size, CLEAR)
    bevel(s, x, y, 20, 10, STEEL[4], STEEL[3], STEEL[2])
    bevel(s, x, y + 10, 20, 7, STEEL[2], STEEL[1], STEEL[0])
    fill_ellipse(s, x + 7, y + 5, 5.5, 4, INK)
    fill_ellipse(s, x + 7, y + 5, 4.5, 3, STEEL[0])
    draw_line_px(s, x + 3, y + 5, x + 10, y + 4, STEEL[3])
    draw_line_px(s, x + 6, y + 2, x + 7, y + 7, STEEL[3])
    for k in range(3):
        fill_rect(s, x + 2, y + 11 + k * 2, 11, 1, INK)
    fill_rect(s, x + 16, y + 12, 2, 2, GREEN[2])
    fill_rect(s, x + 17, y - 5, 1, 10, STEEL[4])
    fill_rect(s, x + 15, y - 3, 5, 1, STEEL[4])
    put_px(s, x + 17, y - 6, RED[2])
    img.alpha_composite(add_outline(s, INK))


CLUMPS = (  # masses de feuillage de l'avant vers le fond : centre, rayons
    (17, 20, 11, 6), (32, 21, 9.5, 6), (14, 12, 9, 7), (34, 13, 10, 7), (24, 9, 11, 8), (24, 16, 12, 8),
)


def blossom(x, y):
    """Feuillage en fleurs : la première masse touchée donne la lumière, les paquets de 2 px déchirent les contours."""
    leaf = hash2d(x // 2, (y + x // 2 % 2) // 2, 147)
    for cx, cy, rx, ry in CLUMPS:
        dx, dy = (x + 0.5 - cx) / rx, (y + 0.5 - cy) / ry
        if math.hypot(dx, dy) < 0.82 + leaf % 4 * 0.07:
            light = 2.3 - dx * 1.1 - dy * 1.6 + (leaf // 8 % 3 - 1) * 0.55
            return MAGENTA[max(0, min(4, int(light)))]
    return None


def holo_tree():
    """Cerisier holographique : lignes de balayage, frange cyan à gauche et violette à droite, bac à projecteur."""
    img = tree_canvas(17, 4, 50)
    crown = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    for a, b in (((24, 40), (24, 26)), ((24, 32), (14, 20)), ((24, 30), (34, 19))):
        draw_line_px(crown, *a, *b, CYAN[3], 2)
    crown.alpha_composite(paint(blossom, TREE_W, TREE_H))
    src = crown.copy().load()
    px = crown.load()
    for y in range(TREE_H):
        for x in range(TREE_W):
            col = src[x, y]
            if not col[3]:
                continue
            if x > 0 and not src[x - 1, y][3]:
                col = CYAN[2]
            elif x < TREE_W - 1 and not src[x + 1, y][3]:
                col = VIOLET[2]
            px[x, y] = fade(col, 160 if y % 3 == 2 else 240)
    img.alpha_composite(crown)
    for x, y in ((7, 26), (41, 27), (35, 33), (11, 33), (30, 30), (16, 29)):
        fill_rect(img, x, y, 2, 1, MAGENTA[3])
    s = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    bevel(s, 10, 37, 28, 5, STEEL[4], STEEL[2], STEEL[1])
    fill_rect(s, 13, 38, 22, 3, CYAN[0])
    fill_rect(s, 18, 38, 12, 3, CYAN[2])
    fill_rect(s, 21, 39, 6, 1, CYAN[4])
    bevel(s, 11, 42, 26, 9, STEEL[2], STEEL[1], STEEL[0])
    fill_rect(s, 12, 44, 24, 2, MAGENTA[1])
    fill_rect(s, 12, 44, 24, 1, MAGENTA[3])
    fill_rect(s, 14, 48, 4, 1, CYAN[2])
    img.alpha_composite(add_outline(s, INK))
    return img


def charger():
    """Borne de recharge : totem à liseré vert, éclair, pistolet orange dont le câble traîne au sol."""
    img = tree_canvas(16, 4, 50)
    s = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    bevel(s, 10, 46, 26, 5, CONCRETE[4], CONCRETE[3], CONCRETE[1])
    fill_rect(s, 11, 48, 24, 1, GOLD[2])
    bevel(s, 13, 5, 15, 42, STEEL[5], STEEL[3], STEEL[1])
    fill_rect(s, 14, 6, 3, 40, STEEL[4])
    fill_rect(s, 25, 6, 2, 40, STEEL[2])
    fill_rect(s, 14, 7, 13, 1, GREEN[3])
    fill_rect(s, 14, 8, 13, 1, GREEN[2])
    fill_rect(s, 16, 11, 9, 8, INK)
    for k, w in enumerate((7, 5, 3)):
        fill_rect(s, 17, 12 + k * 2, w, 1, GREEN[2])
    stamp(s, ("....##", "...##.", "..##..", ".####.", "..##..", ".##...", ".#...."), 17, 24, {"#": GREEN[1]})
    for k in range(4):
        fill_rect(s, 17, 36 + k * 2, 8, 1, STEEL[1])
    cable = [(31, 22), (32, 28), (33, 35), (33, 41), (36, 45), (39, 47), (37, 50), (31, 51), (26, 50)]
    for (xa, ya), (xb, yb) in zip(cable, cable[1:]):
        draw_line_px(s, xa, ya, xb, yb, INK, 3)
    for (xa, ya), (xb, yb) in zip(cable, cable[1:]):
        draw_line_px(s, xa, ya, xb, yb, NIGHT[4])
    fill_rect(s, 28, 15, 3, 9, STEEL[1])
    bevel(s, 29, 14, 5, 5, ORANGE[3], ORANGE[2], ORANGE[0])
    bevel(s, 30, 19, 3, 5, STEEL[3], STEEL[1], INK)
    img.alpha_composite(add_outline(s, INK))
    glow_on_empty(img, 20, 10, 16, 14, GREEN[2], 80)
    return img


def morris_column():
    """Colonne Morris d'aujourd'hui : dôme, couronne au néon, affiches lumineuses AUBE+ et concert."""
    img = tree_canvas(16, 4, 50)
    s = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    for cx, cy, rx, ry, col in ((24, 13, 13, 10, TEAL[1]), (22.5, 12.5, 10, 8.5, TEAL[2]), (20, 11, 5.5, 5, TEAL[3])):
        fill_ellipse(s, cx, cy, rx, ry, col)
    s.paste(CLEAR, (0, 13, TREE_W, TREE_H))
    fill_rect(s, 23, 1, 2, 3, GOLD[3])
    bevel(s, 10, 12, 28, 5, TEAL[4], TEAL[2], TEAL[1])
    fill_rect(s, 11, 14, 26, 1, MAGENTA[3])
    fill_rect(s, 11, 15, 26, 1, MAGENTA[1])
    fill_rect(s, 13, 17, 22, 28, INK)
    for x in range(14, 34):
        t = (x - 14) / 19
        for y in range(18, 44):
            poster = GOLD if x < 25 else VIOLET
            col = poster[3 if y < 26 else 2 if y < 36 else 1]
            put_px(s, x, y, lerp_color(col, INK, max(0.0, abs(t - 0.4) * 1.5 - 0.35)))
    fill_ellipse(s, 19.5, 33, 4, 4, GOLD[4])
    fill_rect(s, 14, 33, 11, 5, GOLD[1])
    fill_rect(s, 14, 33, 11, 1, GOLD[4])
    fill_rect(s, 15, 40, 8, 1, GOLD[4])
    fill_ellipse(s, 29, 26, 3, 3.5, CYAN[3])
    fill_rect(s, 27, 30, 5, 7, MAGENTA[2])
    fill_rect(s, 27, 39, 5, 1, WHITE)
    fill_rect(s, 25, 18, 1, 26, INK)
    bevel(s, 11, 44, 26, 7, TEAL[3], TEAL[1], TEAL[0])
    img.alpha_composite(add_outline(s, INK))
    glow_on_empty(img, 24, 28, 18, 20, GOLD[2], 60)
    return img


# --- Métro : station abandonnée, faïence sale, bande podotactile, fosse électrique ---

SLATE = ramp("#1a2134 #242d44 #2c3751 #374564 #4c5d82")  # carrelage du sol
CLAY = ramp("#40323a #6f5636 #9c7a38 #cda445 #f6de8a")  # dalles podotactiles
ENAMEL = ramp("#4a5478 #7381a8 #97a5c9 #b7c4e2 #dbe5f8")  # faïence blanche
FONT = {
    "L": ("#..", "#..", "#..", "#..", "###"), "I": ("#", "#", "#", "#", "#"),
    "G": (".###", "#...", "#.##", "#..#", ".###"), "N": ("#..#", "##.#", "#.##", "#..#", "#..#"),
    "E": ("###", "#..", "##.", "#..", "###"), "0": (".#.", "#.#", "#.#", "#.#", ".#."),
    "A": (".#.", "#.#", "###", "#.#", "#.#"), "U": ("#.#", "#.#", "#.#", "#.#", "###"),
    "B": ("##.", "#.#", "##.", "#.#", "##."), "S": (".##", "#..", ".#.", "..#", "##."),
    "O": ("###", "#.#", "#.#", "#.#", "###"), "R": ("##.", "#.#", "##.", "#.#", "#.#"),
    "T": ("###", ".#.", ".#.", ".#.", ".#."), "C": (".##", "#..", "#..", "#..", ".##"),
    "+": ("...", ".#.", "###", ".#.", "..."), " ": ("..",),
}


def write(img, text, x, y, col):
    """Texte en capitales de 5 px de haut, chasse proportionnelle."""
    for letter in text:
        stamp(img, FONT[letter], x, y, {"#": col})
        x += len(FONT[letter][0]) + 1


def metro_ground(variant):
    """Grands carreaux gris-bleu de 16 px, un terni par case, une case sur deux fêlée."""
    cracks = (((3, 9, 7, 12), (7, 12, 9, 11), (9, 11, 13, 14)), (), ((22, 21, 25, 25), (25, 25, 24, 29)), ())[variant]
    dull = (3, 0, 1, 2)[variant]

    def px(x, y):
        u, v = x % 16, y % 16
        if u == 0 or v == 0:
            return SLATE[0]
        tile = x // 16 + y // 16 * 2
        base = SLATE[1] if tile == dull else SLATE[2]
        if (u == 1 or v == 1) and u + v < 13:
            return SLATE[3] if tile != dull else SLATE[2]
        if u == 15 or v == 15:
            return SLATE[1]
        return SLATE[3] if u + v in (11, 12) and 3 < u < 9 and tile == (dull + 2) % 4 else base

    img = paint(px)
    for x0, y0, x1, y1 in cracks:
        draw_line_px(img, x0, y0 + 1, x1, y1 + 1, SLATE[3])
        draw_line_px(img, x0, y0, x1, y1, SLATE[0])
    return img


def metro_puddle(img):
    """Infiltration : flaque froide où brille un tube encore allumé."""
    puddle(img, ((15, 17, 12, 6), (22, 13, 6, 4), (8, 20, 6, 4)),
           ((13, 11, 23, 3, STEEL[1:]), (23, 10, 18, 2, CYAN)), (SLATE[0], lerp_color(SLATE[3], CYAN[0], 0.4), SLATE[4]))


def metro_tickets(img):
    """Tickets magnétiques périmés, piste brune au dos."""
    for x, y, lean in ((4, 9, 1), (15, 15, -1), (6, 21, 0)):
        paper(img, x, y, 11, 5, lean, ENAMEL[4], ((2, 2, 9, RUST[1]), (3, 4, 3, VIOLET[2]), (8, 4, 2, ENAMEL[1])))


def metro_vent(img):
    """Bouche d'aération au ras du sol ; une ampoule ambrée veille encore dessous."""
    fill_rect(img, 3, 10, 26, 13, SLATE[0])
    bevel(img, 4, 10, 24, 12, STEEL[2], STEEL[1], INK)
    for x in range(6, 26, 3):
        glow = 2 - abs(x - 15) // 4
        for y in range(12, 20):
            put_px(img, x, y, GOLD[glow] if glow >= 0 and y > 13 else INK)
            put_px(img, x + 1, y, GOLD[max(0, glow - 1)] if glow > 0 and y > 13 else INK)


CHALK_SUN = (
    "...........b...........",
    "...b.......a......b....",
    "....a......b.....a.....",
    ".....b..........b......",
    ".......babaabab........",
    ".....ab........ba......",
    "....b............a.....",
    "....a...w....w...b.....",
    "...b....w....w....a....",
    "ba.a..............b.aab",
    "...b...w......w...a....",
    "....a...ww..ww...b.....",
    "....b.....ww.....a.....",
    ".....ab........ab......",
    ".......baababab........",
    ".....b..........a......",
    "....a......b.....b.....",
    "...b.......a......a....",
    "...........b...........",
)


def metro_chalk(img):
    """Soleil dessiné à la craie par un enfant qui ne l'a jamais vu."""
    stamp(img, CHALK_SUN, 4, 6, {"a": fade(GOLD[3], 235), "b": fade(GOLD[2], 170), "w": fade(WHITE, 215)})


def tactile(x, y, mask):
    """Dalles podotactiles ocre : plots ronds tous les 8 px, joints tous les 16 px."""
    u, v = x % 8, y % 8
    if x % 16 == 15 or y % 16 == 15:
        return CLAY[1]
    if 2 <= u <= 5 and 2 <= v <= 5 and (u, v) not in ((2, 2), (5, 5), (2, 5), (5, 2)):
        return CLAY[4] if u + v < 6 else CLAY[3] if u + v < 8 else CLAY[1]
    if (u, v) in ((5, 5), (4, 6), (5, 6), (6, 4), (6, 5)):
        return CLAY[1]
    return CLAY[2]


BALLAST = ramp("#0c0c1c #14152a #1d2038 #2a2f4c")
ARCS = {  # images 1 et 2 : arc de la gaine au rail, puis gerbe d'étincelles
    1: ((22, 8), (21, 9), (20, 10), (21, 11), (22, 11), (23, 12), (22, 13), (21, 14)),
    2: ((18, 12), (25, 11), (23, 14), (19, 17), (26, 16)),
}


def spark(x, y, mask, frame):
    """Couleur de l'arc sous ce pixel, ou None ; seulement aux extrémités de la fosse pour rester un événement."""
    if frame == 0 or not mask & N or not mask & (E | W):
        return None
    if (x, y) in ARCS[frame]:
        return CYAN[4]
    near = any((x + dx, y + dy) in ARCS[frame] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    return CYAN[2 if frame == 1 else 1] if near else None


def rail_bed(x, y, mask, frame):
    """Fosse : ballast, traverses, deux rails où court un reflet bleu ; voie verticale dans une tranchée nord-sud."""
    arc = spark(x, y, mask, frame)
    if arc:
        return arc
    upright = mask & (E | W) == E | W
    along, across = (y, x - 6) if upright else (x, y - 12)
    for rail in (3, 14):
        k = across - rail
        if k == -1:
            return INK
        if k in (0, 1):
            return CYAN[3 - k] if (along + 32 - frame * 11) % 32 < 5 else STEEL[4 - k * 2]
        if k == 2:
            return BALLAST[0]
    if -1 <= across <= 19 and 3 <= along % 16 < 9:
        wood = lerp_color(BALLAST[3], RUST[0], 0.4)
        return (BALLAST[3], wood, wood, BALLAST[2], BALLAST[2], BALLAST[0])[along % 16 - 3]
    n = hash2d(x // 2, y // 2, 161) % 9
    return BALLAST[2] if n == 0 else BALLAST[0] if n < 4 else BALLAST[1]


def platform_face(x, y, mask, frame):
    """Nez de quai : béton sombre et gaine électrique à voyants."""
    arc = spark(x, y + 3, mask, frame)
    if arc:
        return arc
    if y in (4, 5):
        return CYAN[2] if x % 16 == 6 and y == 4 else NIGHT[3] if y == 4 else INK
    return SLATE[0] if y == 0 or y > 6 or x % 16 == 0 else SLATE[1]


def platform_tile(x, y, mask):
    """Quai propre : dalles de granito, éclats clairs et sombres épars."""
    u, v = x % 16, y % 16
    if u == 15 or v == 15:
        return SLATE[2]
    base = lerp_color(SLATE[3], SLATE[4], 0.6 if (x // 16 + y // 16) % 2 else 0.4)
    if u == 0 or v == 0:
        return SLATE[4]
    n = hash2d(x * 5 + y * 3, y * 7 - x, 191) % 23
    return lerp_color(base, STEEL[3], 0.45) if n == 0 else SLATE[3] if n == 1 else base


def enamel(x, y):
    """Carreau de faïence biseauté 8×4 posé en quinconce, quelques-uns ternis."""
    row = y // 4
    sx = (x + row % 2 * 4) % TILE
    u, v = sx % 8, y % 4
    if u == 7 or v == 3:
        return ENAMEL[0]
    n = hash2d(sx // 8, row, 171) % 11
    if n == 0:
        return ENAMEL[1]
    return ENAMEL[4] if v == 0 and u < 5 and n > 4 else ENAMEL[2] if v == 2 or u == 6 else ENAMEL[3]


def metro_wall(window, upper):
    """Faïence blanche : ombre du plafond et plaque « LIGNE 0 » en haut, affiche lumineuse HELIA et plinthe en bas."""
    def px(x, y):
        col = enamel(x, y)
        if upper:
            return INK if y < 2 else lerp_color(col, INK, max(0.0, 0.75 - y * 0.075))
        return lerp_color(col, SLATE[1], max(0.0, (y - 14) / 22))

    img = paint(px)
    if upper:
        if window:
            fill_rect(img, 0, 10, 32, 13, fade(INK, 150))
            bevel(img, 1, 9, 30, 12, WHITE, CYAN[0], ENAMEL[2])
            write(img, "LIGNE 0", 3, 13, WHITE)
        for y, col in ((27, CYAN[0]), (28, CYAN[1]), (29, CYAN[0])):
            fill_rect(img, 0, y, TILE, 1, col)
        return img
    if window:
        helia_poster(img)
    fill_rect(img, 0, 27, TILE, 1, SLATE[4])
    fill_rect(img, 0, 28, TILE, 3, SLATE[1])
    fill_rect(img, 0, 31, TILE, 1, INK)
    return img


def helia_poster(img):
    """Affiche rétroéclairée : demi-soleil HELIA sur sa ligne d'horizon, AUBE+."""
    tint_near(img, 16, 13, 19, GOLD[3], 0.55)
    fill_rect(img, 3, 2, 26, 23, INK)
    bevel(img, 4, 3, 24, 21, STEEL[4], STEEL[2], STEEL[1])
    for y in range(4, 23):
        fill_rect(img, 5, y, 22, 1, GOLD[4 if y < 9 else 3 if y < 15 else 2])
    for a in range(1, 8):
        ang = a * math.pi / 8
        for r in (6, 7, 8):
            put_px(img, round(15.5 + math.cos(ang) * r), round(14 - math.sin(ang) * r), GOLD[2])
    for y in range(9, 14):
        half = round(math.sqrt(25 - (13.5 - y) ** 2))
        fill_rect(img, 16 - half, y, half * 2, 1, ORANGE[2] if y > 11 else GOLD[2])
    fill_rect(img, 6, 14, 20, 1, GOLD[0])
    write(img, "AUBE+", 7, 17, GOLD[0])


def metro_door():
    """Porte de service bleu-gris sous un bloc vert « SORTIE »."""
    img = paint(enamel)
    for y in range(9):  # raccord avec l'ombre du plafond quand la porte est dans la première rangée de mur
        fill_rect(img, 0, y, TILE, 1, fade(INK, 150 - y * 16))
    for y in range(14, TILE):
        fill_rect(img, 0, y, TILE, 1, fade(SLATE[1], (y - 14) * 11))
    fill_rect(img, 0, 27, TILE, 1, SLATE[4])
    fill_rect(img, 0, 28, TILE, 3, SLATE[1])
    fill_rect(img, 5, 0, 22, 32, INK)
    bevel(img, 6, 8, 20, 23, STEEL[4], STEEL[2], STEEL[0])
    bevel(img, 8, 11, 16, 8, STEEL[1], lerp_color(STEEL[2], STEEL[1], 0.5), STEEL[3])
    bevel(img, 8, 21, 16, 8, STEEL[1], lerp_color(STEEL[2], STEEL[1], 0.5), STEEL[3])
    fill_rect(img, 21, 19, 3, 2, GOLD[3])
    fill_rect(img, 21, 21, 3, 1, INK)
    tint_near(img, 16, 8, 14, GREEN[2], 0.45)
    fill_rect(img, 3, 0, 26, 9, INK)
    fill_rect(img, 4, 0, 24, 8, GREEN[1])
    fill_rect(img, 4, 0, 24, 1, GREEN[2])
    write(img, "SORTIE", 6, 2, WHITE)
    fill_rect(img, 0, 31, TILE, 1, INK)
    return img


def metro_roof(col, upper):
    """Masse sombre du plafond : arête soulignée, poutrelles à peine visibles, gaine d'aération."""
    def px(x, y):
        a = (y if upper else FAR, x if col == 0 else FAR, 31 - x if col == 2 else FAR)
        d = min(a)
        if d < 4:
            return (INK, SLATE[4], SLATE[3], SLATE[1])[d]
        if y % 16 in (14, 15) or x % 32 in (30, 31):
            return BALLAST[1] if y % 16 == 14 or x % 32 == 30 else INK
        return BALLAST[0]

    img = paint(px)
    if col == 3:
        bevel(img, 7, 7, 19, 16, SLATE[4], SLATE[2], SLATE[0])
        for y in range(10, 21, 3):
            fill_rect(img, 9, y, 15, 2, INK)
            fill_rect(img, 9, y + 2, 15, 1, SLATE[3])
        fill_rect(img, 22, 8, 2, 1, RED[2])
    return img


def pillar_body(img, x, y, w, h, shade):
    """Fût carré : trois quarts de face éclairée, arête puis retour à l'ombre."""
    edge = x + w * 3 // 4
    for yy in range(y, y + h):
        for xx in range(x, x + w):
            col = shade(xx, yy)
            if xx >= edge:
                col = lerp_color(col, WHITE, 0.3) if xx == edge else lerp_color(col, NIGHT[1], 0.5)
            put_px(img, xx, yy, col)


def tiled_pillar():
    """Pilier de faïence au numéro de ligne, large de 32 px exactement : répété, il devient un mur."""
    img = tree_canvas(16, 3, 51)
    s = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    fill_rect(s, 8, 1, 32, 51, INK)
    fill_rect(s, 9, 2, 30, 6, SLATE[1])
    fill_rect(s, 9, 2, 30, 1, SLATE[3])
    pillar_body(s, 9, 9, 30, 37, lambda x, y: lerp_color(enamel(x, y), INK, max(0.0, 0.5 - (y - 9) * 0.06)))
    for y, col in ((13, CYAN[0]), (14, CYAN[1]), (15, CYAN[0])):
        fill_rect(s, 9, y, 23, 1, col)
        fill_rect(s, 32, y, 7, 1, lerp_color(col, INK, 0.5))
    fill_ellipse(s, 20, 26, 7.5, 7.5, INK)
    fill_ellipse(s, 20, 26, 6.5, 6.5, VIOLET[1])
    fill_ellipse(s, 19.4, 25.4, 5.4, 5.4, VIOLET[2])
    stamp(s, (".##.", "#..#", "#..#", "#..#", "#..#", ".##."), 18, 23, {"#": WHITE})
    bevel(s, 9, 45, 30, 6, SLATE[4], SLATE[2], SLATE[0])
    fill_rect(s, 32, 46, 7, 5, SLATE[0])
    img.alpha_composite(s)
    return img


def rubble():
    """Éboulis : pan de mur carrelé effondré, fers à béton, poutrelle rouillée, gravats."""
    img = tree_canvas(18, 4, 50)
    bars = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    for x, lean in ((17, -2), (22, -1), (27, 1), (31, 3)):
        draw_line_px(bars, x, 18, x + lean, 9, RUST[2])
        draw_line_px(bars, x + lean, 9, x + lean * 2 + 1, 5, RUST[2])
    img.alpha_composite(add_outline(bars, INK))
    slab = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    face = [(10, 44), (13, 19), (18, 16), (21, 18), (25, 13), (30, 15), (33, 12), (31, 44)]
    poly(slab, [(33, 12), (38, 16), (36, 45), (31, 44)], CONCRETE[1])
    poly(slab, face, CONCRETE[3])
    px = slab.load()
    for y in range(TREE_H):
        for x in range(TREE_W):
            if px[x, y] == CONCRETE[3]:
                skew = (y - 44) // 5
                if noise(x % 32, y % 32, 8, 8, 201) > 0.42 and y > 19:
                    px[x, y] = lerp_color(enamel((x + skew) % 32, y), INK, 0.12)
                elif not px[x, y - 1][3]:
                    px[x, y] = STEEL[4]
    img.alpha_composite(add_outline(slab, INK))
    beam = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    for k, col in enumerate((RUST[3], RUST[2], RUST[0], RUST[1], RUST[1], RUST[2], RUST[0])):
        draw_line_px(beam, 6, 39 + k, 41, 27 + k, col)
    for x in range(10, 41, 7):
        put_px(beam, x, 42 - (x - 6) * 12 // 35, GOLD[3])
    img.alpha_composite(add_outline(beam, INK))
    for body, top in (
        (((7, 50), (8, 43), (14, 40), (20, 44), (21, 51)), ((8, 43), (14, 40), (20, 44), (13, 46))),
        (((27, 51), (28, 43), (35, 39), (41, 44), (41, 50)), ((28, 43), (35, 39), (41, 44), (33, 47))),
        (((17, 52), (18, 47), (24, 44), (30, 47), (31, 52)), ((18, 47), (24, 44), (30, 47), (23, 49))),
    ):
        chunk = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
        poly(chunk, body, CONCRETE[2])
        poly(chunk, [body[0], top[0], top[3], (top[3][0], 51)], CONCRETE[3])
        poly(chunk, top, STEEL[3])
        draw_line_px(chunk, *top[0], *top[1], STEEL[4])
        img.alpha_composite(add_outline(chunk, INK))
    return img


LOOP = ((36, 19), (40, 23), (41, 29), (39, 34), (36, 36))  # câble qui pend au flanc du pilier


def cabled_pillar():
    """Pilier de béton nu : gros câbles enroulés en spirale, boucle qui pend, boîtier pirate à voyants."""
    img = tree_canvas(16, 4, 50)
    s = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    fill_rect(s, 11, 1, 26, 6, SLATE[1])
    fill_rect(s, 11, 1, 26, 1, SLATE[3])
    pillar_body(s, 13, 7, 22, 42, lambda x, y: CONCRETE[3] if noise(x % 32, y % 32, 8, 8, 181) < 0.35 else CONCRETE[4])
    fill_rect(s, 13, 7, 22, 3, CONCRETE[1])
    fill_rect(s, 13, 10, 1, 38, STEEL[3])
    for y0, tones in ((14, CYAN), (24, MAGENTA), (40, GOLD)):
        for x in range(11, 37):
            t = (x - 11) / 25
            y = y0 + round(5 * t + 3 * math.sin(t * math.pi))
            shade = max(0.0, (t - 0.66) * 1.4)
            for k, tone in enumerate((INK, tones[3], tones[2], tones[1], INK)):
                put_px(s, x, y + k - 2, lerp_color(tone, INK, shade))
    for thick, col in ((3, INK), (1, CYAN[2])):
        for (xa, ya), (xb, yb) in zip(LOOP, LOOP[1:]):
            draw_line_px(s, xa, ya, xb, yb, col, thick)
    fill_rect(s, 14, 29, 14, 10, INK)
    bevel(s, 15, 30, 12, 8, STEEL[4], STEEL[2], STEEL[1])
    fill_rect(s, 17, 32, 5, 3, CYAN[2])
    fill_rect(s, 17, 32, 5, 1, CYAN[4])
    fill_rect(s, 24, 32, 1, 1, GREEN[3])
    fill_rect(s, 24, 34, 1, 1, RED[2])
    bevel(s, 10, 46, 28, 5, CONCRETE[4], CONCRETE[2], CONCRETE[0])
    img.alpha_composite(add_outline(s, INK))
    return img


# --- Hôpital : trop propre, trop froid ; lino ciré, faïence blanche, turquoise, ligne violette ---

LINO = ramp("#2c3c4c #384c5a #415865 #4f6973 #86a6a9")
PLASTER = ramp("#4a5c75 #7d94a8 #a9bfca #cbdde1 #edf8f5")  # murs blancs sous un tube froid
AQUA = ramp("#0b303c #115460 #1a7a80 #35b0a4 #a2ebda")  # plinthes, portes, rideaux
FLOOD = ramp("#0b2536 #113648 #174557 #2a7280 #86cfc8")
RIBS = (
    "...#.#...", "....#....", ".##.#.##.", "#..###..#", ".##.#.##.", "#..###..#",
    ".##.#.##.", "#..###..#", ".#..#..#.", "....#....", "...###...",
)
BRAIN = (
    "...###...", ".###.###.", "##.#.#.##", "#.##.##.#", "##.#.#.##",
    "#.##.##.#", "#..#.#..#", "##.#.#.##", ".###.###.", "...###...",
)


def hopital_ground(variant):
    """Damier de lino ciré, deux tons à peine écartés ; la cire accroche des éclats obliques."""
    gx, gy, length = ((3, 4, 7), (0, 0, 0), (19, 20, 9), (22, 5, 4))[variant]

    def px(x, y):
        u, v = x % 16, y % 16
        base = LINO[1 + (x // 16 + y // 16) % 2]
        if u == 0 or v == 0:
            return lerp_color(base, LINO[0], 0.4)
        step = (x - gx) + (y - gy)
        if gy <= y < gy + length and (length - 1 <= step < length + 2 or step == length + 3):
            return lerp_color(base, LINO[4], 0.16)
        return base

    return paint(px)


def hopital_puddle(img):
    """Fuite : flaque turquoise où tremble un tube blanc."""
    puddle(img, ((14, 17, 11, 6), (22, 14, 7, 4.5), (9, 21, 7, 3.5)),
           ((13, 11, 23, 2.6, PLASTER), (22, 10, 19, 2, VIOLET)), (LINO[0], lerp_color(FLOOD[2], LINO[2], 0.4), LINO[4]))


def hopital_xray(img):
    """Radiographie tombée au sol, encore luminescente, et son compte rendu."""
    paper(img, 15, 14, 11, 12, -1, PLASTER[3],
          ((3, 3, 6, PLASTER[1]), (3, 5, 8, PLASTER[1]), (4, 7, 7, PLASTER[1]), (4, 10, 4, VIOLET[2])))
    fill_rect(img, 5, 6, 13, 15, INK)
    bevel(img, 4, 5, 13, 15, CYAN[2], CYAN[0], CYAN[0])
    stamp(img, RIBS, 6, 7, {"#": CYAN[3]})


def hopital_pills(img):
    """Flacon renversé, gélules bicolores éparpillées."""
    fill_ellipse(img, 12, 20, 9, 3, fade(INK, 130))
    bevel(img, 4, 12, 13, 8, ORANGE[3], ORANGE[2], ORANGE[0])
    fill_rect(img, 7, 13, 6, 6, PLASTER[4])
    fill_rect(img, 8, 15, 4, 1, PLASTER[1])
    bevel(img, 17, 11, 3, 10, PLASTER[4], PLASTER[2], PLASTER[0])
    for x, y, tones in ((22, 14, MAGENTA), (25, 19, CYAN), (20, 23, VIOLET), (13, 24, MAGENTA), (27, 10, VIOLET)):
        fill_rect(img, x, y + 1, 5, 2, INK)
        fill_rect(img, x, y, 2, 2, tones[2])
        fill_rect(img, x + 2, y, 2, 2, PLASTER[4])


CARE_MASK = (
    "...lll..............lll...",
    "..l..wwwwwwwwwwwwwwww..l..",
    ".l...aaaaaaaaaaaaaaaa...l.",
    "l....bbbbbbbbbbbbbbbb....l",
    "l....aaaaaaaaaaaaaaaa....l",
    "l....bbbbbbbbbbbbbbbb....l",
    "l....aaaaaaaaaaaaaaaa....l",
    "l....bbbbbbbbbbbbbbbb....l",
    ".l...aaaaaaaaaaaaaaaa...l.",
    "..l...aaaaaaaaaaaaaa...l..",
    "...lll..bbbbbbbbbb..lll...",
)


def hopital_mask(img):
    """Masque de soin oublié, plis turquoise, élastiques détendus."""
    stamp(img, CARE_MASK, 3, 12, dict.fromkeys("labw", INK))
    stamp(img, CARE_MASK, 3, 11, {"l": PLASTER[3], "a": AQUA[4], "b": AQUA[3], "w": WHITE})


def hopital_lane(x, y, mask):
    """Lino clair de la voie, un éclat de cire par dalle."""
    u, v = x % 16, y % 16
    if u == 0 or v == 0:
        return lerp_color(LINO[4], LINO[3], 0.55)
    if 9 <= u + v <= 10 and 2 < u < 8 and (x + y) // 16 % 2:
        return lerp_color(LINO[4], PLASTER[3], 0.25)
    return lerp_color(LINO[4], LINO[3], 0.2)


def drip(x, y, mask, frame):
    """Goutte tombée du plafond : anneau qui s'élargit sur trois images, dans les coins sud-ouest sans reflet seulement."""
    if mask & (N | S | W) != S | W:
        return None
    d = math.hypot(x - 17, (y - 16) * 1.7)
    return FLOOD[4 - frame // 2] if abs(d - (2 + frame * 3.6)) < 0.8 else None


def flood(x, y, mask, frame):
    """Eau dormante : le damier noyé tremble sous la surface, un tube encore allumé s'y renverse au nord."""
    ring_tone = drip(x, y, mask, frame)
    if ring_tone:
        return ring_tone
    if mask & N:
        glow = reflections(x, y, frame, ((15, 13, 27, 3.4, PLASTER),))
        if glow:
            return lerp_color(glow, FLOOD[1], 0.25 + (y - 13) / 22)
    ripple = ripples(x, y, frame, FLOOD)
    if ripple:
        return ripple
    phase = frame * math.tau / 3
    u, v = x * math.tau / TILE, y * math.tau / TILE
    sx, sy = math.floor(x + 1.4 * math.sin(2 * v + phase)), math.floor(y + 0.9 * math.sin(2 * u + phase))
    if sx % 16 == 0 or sy % 16 == 0:
        return FLOOD[0]
    return FLOOD[1 + (sx // 16 + sy // 16) % 2]


def flood_face(x, y, mask, frame):
    """Cloison carrelée à demi noyée : filet turquoise, ligne d'eau verdâtre."""
    if y >= 7:
        return FLOOD[4] if (x + frame * 3) % 11 < 5 and y == 7 else FLOOD[2]
    if y == 0:
        return PLASTER[0]
    if y == 2:
        return AQUA[2]
    tone = PLASTER[1] if x % 8 != 7 and y != 4 else PLASTER[0]
    return lerp_color(tone, FLOOD[1], y * 0.11)


def clinic_tiles(x, y, mask):
    """Carrelage blanc de 8 px aux joints froids ; un carreau turquoise à cheval sur chaque angle de case."""
    x, y = (x + 4) % TILE, (y + 4) % TILE
    u, v = x % 8, y % 8
    if u == 7 or v == 7:
        return lerp_color(PLASTER[0], PLASTER[1], 0.75)
    if x < 8 and y < 8:
        return lerp_color(AQUA[3 if u == 0 or v == 0 else 2], PLASTER[1], 0.4)
    base = lerp_color(PLASTER[1], PLASTER[2], (0.85, 0.65, 0.85, 0.5)[hash2d(x // 8, y // 8, 211) % 4])
    return PLASTER[2] if (u == 0 or v == 0) and u + v < 6 else base


def lightbox(img, x, y):
    """Négatoscope : caisson blanc, un thorax et un cerveau en négatif."""
    tint_near(img, x + 13, y + 7, 22, CYAN[3], 0.6)
    fill_rect(img, x - 1, y - 1, 28, 17, INK)
    bevel(img, x, y, 26, 15, STEEL[5], CYAN[4], STEEL[3])
    for fx, film, dy in ((x + 2, RIBS, 0), (x + 14, BRAIN, 1)):
        fill_rect(img, fx, y + 1, 10, 13, CYAN[1])
        fill_rect(img, fx, y + 1, 10, 1, CYAN[2])
        stamp(img, film, fx, y + 2 + dy, {"#": CYAN[4]})


def porthole(img, cx, cy, r):
    """Hublot cerclé d'acier, lumière verte derrière la vitre et reflet oblique."""
    tint_near(img, cx, cy, r * 2.2, AQUA[4], 0.6)
    for grow, col in ((2, INK), (1, STEEL[4]), (0, INK)):
        fill_ellipse(img, cx, cy, r + grow, r + grow, col)
    for y in range(int(cy - r), int(cy + r + 1)):
        for x in range(int(cx - r), int(cx + r + 1)):
            if math.hypot(x + 0.5 - cx, y + 0.5 - cy) < r - 0.6:
                slant = (x - cx) + (y - cy)
                put_px(img, x, y, WHITE if -5 <= slant < -2 else AQUA[4] if slant < 1 else AQUA[3] if slant < 6 else AQUA[2])


def hopital_wall(window, upper):
    """Mur blanc : applique et hublot en haut, négatoscope, main courante et soubassement turquoise en bas."""
    def px(x, y):
        if upper and y < 3:
            return (INK, PLASTER[0], PLASTER[1])[y]
        if x < 2:
            return PLASTER[1 if x == 0 else 4]
        spread = abs(x - 15.5) - (3 + (y - 5) * 0.55 if upper else 13)  # cône de l'applique, élargi sur l'étage du bas
        if spread < 0:
            return PLASTER[4 if upper and spread < -3 and y < 15 else 3]
        return PLASTER[3] if spread < 2 and (x + y) % 2 else PLASTER[2]

    img = paint(px)
    if upper:
        bevel(img, 11, 3, 10, 3, STEEL[4], STEEL[3], STEEL[1])
        fill_rect(img, 12, 5, 8, 1, WHITE)
        if window:
            porthole(img, 16, 16, 6)
        for y, col in ((27, PLASTER[1]), (28, AQUA[3]), (29, AQUA[2]), (30, AQUA[2]), (31, AQUA[1])):
            fill_rect(img, 0, y, TILE, 1, col)
        return img
    fill_rect(img, 0, 0, TILE, 1, PLASTER[1])
    if window:
        lightbox(img, 3, 2)
    else:
        bevel(img, 5, 4, 22, 11, PLASTER[2], PLASTER[3], PLASTER[4])
    for y, col in ((18, WHITE), (19, PLASTER[1])):
        fill_rect(img, 0, y, TILE, 1, col)
    for y in range(20, 29):
        fill_rect(img, 0, y, TILE, 1, AQUA[3 if y == 20 else 2 if y < 26 else 1])
    fill_rect(img, 0, 21, 1, 7, AQUA[1])
    fill_rect(img, 1, 21, 1, 7, AQUA[3])
    fill_rect(img, 0, 29, TILE, 2, AQUA[0])
    fill_rect(img, 0, 31, TILE, 1, INK)
    return img


def hopital_door():
    """Porte battante de bloc : deux vantaux turquoise à hublot, plaques d'acier, caisson violet."""
    img = Image.new("RGBA", (TILE, TILE), PLASTER[2])
    bevel(img, 0, 0, 32, 32, PLASTER[4], PLASTER[2], PLASTER[1])
    fill_rect(img, 3, 0, 26, 32, INK)
    fill_rect(img, 4, 1, 24, 7, VIOLET[1])
    fill_rect(img, 4, 1, 24, 1, VIOLET[2])
    write(img, "BLOC", 8, 2, VIOLET[4])
    for x in (4, 16):
        bevel(img, x, 9, 12, 22, AQUA[3], AQUA[2], AQUA[0])
        fill_ellipse(img, x + 6, 15, 4, 4, INK)
        fill_ellipse(img, x + 6, 15, 3, 3, AQUA[4])
        fill_rect(img, x + 4, 13, 2, 2, WHITE)
        fill_rect(img, x + 1, 25, 10, 5, STEEL[3])
        fill_rect(img, x + 1, 25, 10, 1, STEEL[5])
    for x in (13, 17):
        fill_rect(img, x, 19, 2, 5, STEEL[5])
    fill_rect(img, 0, 31, TILE, 1, INK)
    return img


def hopital_roof(col, upper):
    """Dessus des cloisons : faux plafond sombre en dalles de 16 px, rive blanche doublée de turquoise."""
    def px(x, y):
        d = min(y if upper else FAR, x if col == 0 else FAR, 31 - x if col == 2 else FAR)
        if d < 5:
            return (INK, PLASTER[4], PLASTER[2], AQUA[2], AQUA[0])[d]
        u, v = x % 16, y % 16
        if u == 15 or v == 15:
            return NIGHT[1]
        return lerp_color(INK, NIGHT[0], 0.9 if (x // 16 + y // 16) % 2 else 0.6)

    img = paint(px)
    if col == 3:
        air_unit(img, 6, 8)
    return img


def air_unit(img, x, y):
    """Bloc de ventilation blanc, croix verte et grille."""
    fill_ellipse(img, x + 12, y + 17, 12, 4, fade(INK, 150))
    s = Image.new("RGBA", img.size, CLEAR)
    bevel(s, x, y, 21, 9, PLASTER[4], PLASTER[3], PLASTER[1])
    bevel(s, x, y + 9, 21, 7, PLASTER[2], PLASTER[1], PLASTER[0])
    for k in range(3):
        fill_rect(s, x + 2, y + 10 + k * 2, 12, 1, INK)
    stamp(s, (".##.", "####", "####", ".##."), x + 15, y + 10, {"#": GREEN[2]})
    fill_ellipse(s, x + 7, y + 4.5, 5, 3.2, PLASTER[0])
    fill_ellipse(s, x + 7, y + 4.5, 3.6, 2.2, INK)
    fill_rect(s, x + 6, y + 4, 2, 1, PLASTER[2])
    img.alpha_composite(add_outline(s, INK))


def folding_screen():
    """Paravent à trois volets sur roulettes : les ailes avancent, donc descendent ; large de 32 px, il se répète."""
    img = tree_canvas(16, 3, 51)
    s = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    for x in range(8, 40):
        k = x - 8
        wing = max(0, 3 - k // 3) if k < 11 else max(0, 3 - (31 - k) // 3) if k > 20 else 0
        top, bottom = 8 + wing, 45 + wing
        tones = (AQUA[1], AQUA[2], AQUA[3]) if k < 11 else (AQUA[1], AQUA[2], AQUA[3]) if k < 21 else (AQUA[2], AQUA[3], AQUA[4])
        fold = (2, 1, 1, 0)[k % 4]
        for y in range(top, bottom):
            col = tones[fold]
            put_px(s, x, y, lerp_color(col, AQUA[0], 0.35) if y > bottom - 5 else col)
        fill_rect(s, x, top, 1, 2, STEEL[4])
        fill_rect(s, x, bottom - 1, 1, 1, STEEL[2])
    for x, wing in ((8, 3), (18, 0), (28, 0), (38, 3)):
        fill_rect(s, x, 6 + wing, 1, 44, STEEL[5])
        fill_rect(s, x + 1, 6 + wing, 1, 44, STEEL[2])
        fill_rect(s, x, 49 + wing - 1, 2, 2, STEEL[1])
    img.alpha_composite(add_outline(s, INK))
    return img


BOTTLES = (  # étagère, x, largeur, hauteur, teinte
    (0, 14, 3, 5, RED[1]), (0, 18, 2, 6, PLASTER[3]), (0, 26, 2, 4, ORANGE[2]), (0, 29, 4, 5, PLASTER[2]),
    (1, 14, 2, 4, PLASTER[3]), (1, 17, 4, 5, VIOLET[2]), (1, 26, 3, 6, AQUA[3]), (1, 30, 3, 4, MAGENTA[2]),
    (2, 14, 4, 4, ORANGE[2]), (2, 19, 2, 5, CYAN[2]), (2, 26, 5, 4, PLASTER[3]), (2, 32, 1, 5, RED[2]),
)


def medicine_cabinet():
    """Armoire à pharmacie : portes vitrées sur des flacons, tiroirs, croix verte allumée."""
    img = tree_canvas(15, 4, 50)
    s = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    bevel(s, 11, 9, 26, 5, WHITE, PLASTER[4], PLASTER[2])
    bevel(s, 11, 14, 26, 37, PLASTER[4], PLASTER[3], PLASTER[1])
    for x in (13, 25):
        fill_rect(s, x, 16, 10, 20, INK)
        fill_rect(s, x + 1, 17, 8, 18, AQUA[0])
    for shelf, x, w, h, col in BOTTLES:
        base = 22 + shelf * 6
        fill_rect(s, x, base - h + 1, w, h - 1, col)
        fill_rect(s, x, base - h, max(1, w - 1), 1, PLASTER[4])
    for y in (22, 28, 34):
        for x in (14, 26):
            fill_rect(s, x, y, 8, 1, PLASTER[1])
    for x in (13, 25):
        draw_line_px(s, x + 2, 31, x + 8, 19, fade(WHITE, 70))
        fill_rect(s, x + (8 if x == 13 else 1), 25, 1, 4, STEEL[5])
    for y in (37, 43):
        bevel(s, 13, y, 22, 5, PLASTER[4], PLASTER[2], PLASTER[0])
        fill_rect(s, 21, y + 2, 6, 1, STEEL[1])
    stamp(s, ("..###..", "..###..", "#######", "#######", "#######", "..###..", "..###.."), 20, 2, {"#": GREEN[2]})
    fill_rect(s, 23, 3, 1, 5, GREEN[3])
    fill_rect(s, 21, 5, 5, 1, GREEN[3])
    img.alpha_composite(add_outline(s, INK))
    glow_on_empty(img, 23.5, 5.5, 15, 11, GREEN[2], 110)
    return img


def leaf(img, x0, y0, x1, y1, half, tones):
    """Feuille en fuseau, de la tige à la pointe : moitié éclairée, moitié à l'ombre, nervure, liseré sombre."""
    length = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / length, (y1 - y0) / length

    def px(x, y):
        dx, dy = x + 0.5 - x0, y + 0.5 - y0
        t, side = (dx * ux + dy * uy) / length, dy * ux - dx * uy
        if not 0 <= t <= 1 or abs(side) > half * math.sin(math.pi * t ** 0.75):
            return None
        lit = side < 0 if ux >= 0 else side > 0
        return tones[3 if abs(side) < 0.5 else 2 if lit else 1]

    img.alpha_composite(add_outline(paint(px, img.width, img.height), tones[0]))


FOLIAGE = ramp("#0a2b33 #146152 #2fa06b #8fe6a0")
FICUS = (  # du fond vers l'avant : pied, pointe, demi-largeur
    (23, 34, 13, 17, 3.4), (25, 34, 33, 16, 3.4), (24, 32, 22, 12, 3.6), (22, 36, 8, 27, 3.4), (26, 36, 37, 26, 3.4),
    (23, 38, 12, 37, 3), (25, 38, 36, 36, 3), (24, 38, 18, 24, 3.4), (25, 38, 30, 25, 3.4),
)


def plant_under_lamp():
    """Plante en pot tenue en vie par un tube violet sur potence."""
    img = tree_canvas(13, 4, 50)
    s = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    for stem in FICUS:
        leaf(s, *stem, FOLIAGE)
    for y in range(39, 51):
        inset = (y - 39) // 5
        for x in range(16 + inset, 32 - inset):
            put_px(s, x, y, PLASTER[4 if x < 19 + inset else 3 if x < 25 else 2 if x < 29 else 1])
    bevel(s, 15, 38, 18, 4, WHITE, PLASTER[3], PLASTER[1])
    fill_rect(s, 17, 45, 14, 2, AQUA[2])
    tint_near(s, 23, 9, 24, VIOLET[3], 0.5)
    for x, col in ((38, STEEL[4]), (39, STEEL[2])):
        fill_rect(s, x, 4, 1, 46, col)
    bevel(s, 35, 48, 8, 3, STEEL[4], STEEL[2], STEEL[1])
    bevel(s, 9, 3, 30, 4, STEEL[5], STEEL[3], STEEL[1])
    fill_rect(s, 10, 7, 27, 2, VIOLET[4])
    img.alpha_composite(add_outline(s, INK))
    glow_on_empty(img, 23, 9, 23, 24, VIOLET[2], 105)
    return img


# --- Nef : église devenue centre de données ; pierre indigo, fibres bleues, vitraux de diodes ---

STONE = ramp("#0f1026 #181a38 #20244a #2c3262 #414a84 #6a74b4 #a8b0e2")
AZURE = ramp("#0b1c50 #143a94 #2b6cf0 #74b4ff #dcefff")  # fibres optiques, plus bleues que le bassin
COOLANT = ramp("#06293c #084a60 #0d7486 #2fc4c4 #c4fff2")
COOLANT_DEEP = lerp_color(COOLANT[1], COOLANT[0], 0.45)
DIODES = (CYAN[2], CYAN[3], MAGENTA[2], CYAN[2], GOLD[2], VIOLET[2], CYAN[2], GREEN[2])


def nef_ground(variant):
    """Dallage d'église posé en losanges, cabochons aux pointes ; une diode veille dans un cabochon sur quatre."""
    def px(x, y):
        dx, dy = min(x, 31 - x), min(y, 31 - y)
        cx, cy = abs(x - 15.5), abs(y - 15.5)
        if max(cx, cy) < 3 or max(dx, dy) < 2.5:  # cabochon du centre, quarts de cabochon aux angles
            lit = variant == 0 and max(cx, cy) < 3
            if max(cx, cy) < 1 and lit:
                return CYAN[3]
            if max(cx, cy) == 2.5 or max(dx, dy) == 2:
                return STONE[0]
            return CYAN[1] if lit else STONE[4] if cx + cy < 1.5 or dx + dy < 1 else STONE[3]
        s, t = x + y - 31, x - y
        if s == 0 or t == 0:
            return STONE[0]
        base = STONE[1] if (s < 0) == (t > 0) else STONE[2]
        if s == 1:
            return lerp_color(base, STONE[4], 0.35)
        return lerp_color(base, STONE[0], 0.4) if s == -1 else base

    img = paint(px)
    x, y, length = ((0, 0, 0), (20, 13, 6), (3, 30, 7), (0, 0, 0))[variant]  # arête mouillée d'un losange
    draw_line_px(img, x, y, x + length, y - length, fade(STONE[5], 92))
    return img


def rose(x, y, cx, cy, r):
    """Verre d'une rosace sous ce pixel : cœur blanc, pétales cyan et magenta alternés, plombs ; None hors du cercle."""
    d = math.hypot(x + 0.5 - cx, y + 0.5 - cy) / r
    if d > 1:
        return None
    turn = math.atan2(y + 0.5 - cy, x + 0.5 - cx) / math.tau * 8 + 8.5
    if d < 0.24:
        return GOLD[4]
    if d < 0.36 or abs(turn % 1 - 0.5) > 0.5 - 0.09 / d:
        return INK
    tones = (CYAN, MAGENTA)[int(turn) % 2]
    return tones[3 if d < 0.62 else 2] if d < 0.86 else VIOLET[3]


def nef_light(img):
    """Lumière de la rosace projetée sur les dalles."""
    for y in range(TILE):
        for x in range(TILE):
            glass = rose(x, 16 + (y - 16) * 1.45, 16, 16, 14)
            if glass and glass != INK:
                put_px(img, x, y, fade(glass, 105))


ENGRAVED_SUN = (
    "....#....", ".#..#..#.", "..#...#..", "...###...", "##.###.##", "...###...", "..#...#..", ".#..#..#.", "....#....",
)
ENGRAVED_CIRCUIT = (  # x, y, largeur, hauteur, ton ; cyan = piste encore sous tension
    (16, 16, 1, 8, CYAN[2]), (12, 19, 4, 1, STONE[0]), (12, 19, 1, 5, STONE[0]), (17, 21, 4, 1, CYAN[1]),
    (20, 18, 1, 3, CYAN[1]), (20, 17, 1, 1, CYAN[3]), (16, 24, 1, 1, CYAN[4]),
)


def nef_tomb(img):
    """Dalle funéraire : soleil gravé et circuit dont une piste vit encore."""
    fill_rect(img, 6, 3, 21, 28, INK)
    bevel(img, 6, 2, 20, 27, STONE[5], STONE[3], STONE[1])
    bevel(img, 8, 4, 16, 23, STONE[1], STONE[3], STONE[4])
    stamp(img, ENGRAVED_SUN, 12, 6, {"#": STONE[0]})
    for x, y, w, h, col in ENGRAVED_CIRCUIT:
        fill_rect(img, x, y, w, h, col)


def nef_cables(img):
    """Trappe ouverte : une gerbe de fibres coupées s'en échappe, bouts incandescents."""
    fill_ellipse(img, 18, 20, 13, 8, fade(AZURE[2], 40))
    bevel(img, 2, 6, 13, 15, STONE[5], STONE[3], STONE[1])
    fill_rect(img, 4, 8, 9, 11, INK)
    fill_rect(img, 5, 14, 7, 5, AZURE[1])
    fill_rect(img, 6, 16, 5, 3, AZURE[3])
    ends = ((24, 6, AZURE), (29, 11, MAGENTA), (28, 17, AZURE), (30, 23, AZURE), (24, 26, MAGENTA), (18, 28, AZURE))
    for k, (x1, y1, tones) in enumerate(ends):
        x0, y0 = 9, 15 + k // 2
        for step in range(25):
            t = step / 24
            x, y = round(x0 + (x1 - x0) * t), round(y0 + (y1 - y0) * t - 5 * math.sin(math.pi * t) * (1 - k * 0.12))
            put_px(img, x, y + 1, INK)
            put_px(img, x, y, tones[1 if t < 0.35 else 2])
        fill_ellipse(img, x1 + 0.5, y1 + 0.5, 2.4, 2.4, fade(tones[2], 110))
        fill_rect(img, x1, y1, 2, 1, tones[4])


def nef_candles(img):
    """Trois cierges à diode collés par leur cire."""
    fill_ellipse(img, 16, 21, 13, 7, fade(GOLD[2], 45))
    fill_ellipse(img, 16, 21.5, 10, 4.2, fade(INK, 150))
    fill_ellipse(img, 16, 21, 9, 3.4, STEEL[3])
    fill_ellipse(img, 15.5, 20.5, 7.5, 2.4, STEEL[5])
    for x, y, h in ((10, 13, 8), (19, 14, 8), (14, 9, 13)):
        candle(img, x, y, h)


def candle(img, x, y, h):
    """Cierge à diode de 4 px : cire blanche ombrée à droite, flamme ambrée."""
    fill_rect(img, x - 1, y, 6, h + 1, INK)
    for k, col in enumerate((STEEL[5], WHITE, STEEL[4], STEEL[3])):
        fill_rect(img, x + k, y, 1, h, col)
    fill_rect(img, x, y, 4, 1, GOLD[4])
    fill_ellipse(img, x + 2, y - 2.5, 3.6, 4, fade(GOLD[2], 92))
    fill_rect(img, x + 1, y - 4, 2, 4, GOLD[3])
    fill_rect(img, x + 1, y - 2, 2, 2, WHITE)
    put_px(img, x + 1, y - 5, GOLD[2])


def fibre(tone, phase):
    """Fibre du tapis de lumière : un paquet blanc y file tous les 32 px."""
    return lambda x, y: AZURE[4] if (x + y + phase) % 32 < 3 else AZURE[3] if (x + y + phase) % 32 < 6 else tone


REFRACTION = (0, 1, 1, 1, 0, -1, -1, -1)  # décalage, deux rangées par deux, de ce qu'on voit sous l'eau


def coolant(x, y, mask, frame):
    """Bassin de refroidissement : armoires de serveurs immergées, que l'eau cyan fait onduler."""
    ripple = ripples(x, y, frame, COOLANT)
    if ripple:
        return ripple
    sx, v = x + REFRACTION[(y + frame * 3) // 2 % 8], y % 32
    u = sx % 16
    if not (2 <= u <= 13 and 3 <= v <= 28):
        return COOLANT[0] if u > 13 and v > 4 else COOLANT_DEEP
    if v < 5 or u == 2:
        return COOLANT[3 if v == 3 else 2]
    if u == 13 or v == 28:
        return COOLANT[0]
    if v % 4 == 3 and u in (5, 6, 9, 10):
        return COOLANT[3 if hash2d(sx // 16 % 2 * 2 + u // 4, v // 4, 511) % 2 else 2]
    return COOLANT[1] if v % 4 else COOLANT_DEEP


def coolant_face(x, y, mask, frame):
    """Margelle de pierre : tuyau de retour, joints des blocs, eau qui l'éclaire d'en bas."""
    if y >= 7:
        return COOLANT[4 if (x + frame * 3) % 11 < 4 and y == 7 else 3 if y == 7 else 1]
    if y == 0:
        return STONE[0]
    if y in (3, 4):
        return STEEL[4 if y == 3 else 1] if x % 16 != 5 else STEEL[0]
    return lerp_color(STONE[1] if x % 16 == 0 else STONE[3], COOLANT[2], y * 0.09)


ONYX_VEINS = (  # dalles noires veinées d'or, dalles grises veinées de pierre
    (GOLD[0], (23, 9), (22, 14)), (GOLD[0], (9, 24), (14, 26)),
    (GOLD[1], (16, 3), (20, 5), (23, 9), (27, 10), (30, 14)), (GOLD[0], (2, 30), (5, 26), (9, 24), (12, 19), (14, 17)),
    (STONE[3], (1, 11), (5, 9), (9, 4), (14, 2)), (STONE[3], (17, 17), (21, 22), (27, 24), (30, 29)),
)


def onyx():
    """Revêtement en damier de marbre noir poli, une dalle sur deux veinée d'or."""
    def px(x, y):
        if x % 16 == 15 or y % 16 == 15:
            return INK
        dark = (x // 16 + y // 16) % 2
        base = lerp_color(STONE[0], STONE[1], 0.4) if dark else lerp_color(STONE[1], STONE[2], 0.75)
        shine = 0.35 if x % 16 == 0 or y % 16 == 0 else 0.22 if (x + y) % 32 in (12, 13, 14, 15, 17) else 0
        return lerp_color(base, STONE[4], shine)

    img = paint(px)
    for col, *points in ONYX_VEINS:
        for (xa, ya), (xb, yb) in zip(points, points[1:]):
            draw_line_px(img, xa, ya, xb, yb, col)
    for x, y in ((20, 5), (23, 9)):
        put_px(img, x, y, GOLD[3])
    slab = img.load()
    return lambda x, y, mask: slab[x, y]


def ogive(x, y, half, spring):
    """Profondeur du pixel dans une baie en arc brisé équilatéral (négatif = hors de la baie)."""
    dx = abs(x - 15.5)
    return 2 * half - math.hypot(dx + half, spring - y) if y < spring else half - dx


def blades(x, y):
    """Lames de serveurs au fond d'une travée : fentes horizontales et rares diodes."""
    n = hash2d(x // 2, y // 3, 251)
    if y % 3 == 1 and x % 2 == 0 and n % 6 == 0:
        return DIODES[n // 8 % 8]
    return STONE[1] if y % 3 == 0 else STONE[0] if y % 3 == 1 else INK


def lancets(x, y):
    """Vitrail bas : deux lancettes en losanges plombés, du cyan au violet, au magenta et à l'or."""
    k = max(ogive(x + 5.5, y, 4.6, 9), ogive(x - 5.5, y, 4.6, 9))
    if k < 0:
        return STONE[5 if k > -1 and x < 16 else 3]
    if k < 0.8 or (x + y) % 6 == 0 or (x - y) % 6 == 0:
        return INK
    pane = hash2d((x + y) // 6, (x - y) // 6, 253) % 6
    tones = (CYAN, VIOLET, MAGENTA, GOLD)[min(3, max(0, (y + pane - 3) // 6))]
    return tones[3 if (x + y) % 6 < 3 else 2]


def tracery(x, y):
    """Vitrail haut : rosace cerclée de pierre sur un fond de verre violet."""
    d = math.hypot(x - 15.5, y - 17.5)
    if d > 9.6:
        return INK if (x + y) % 5 == 0 or (x - y) % 5 == 0 else VIOLET[1 if y < 14 else 0]
    return rose(x, y, 16, 18, 8.4) or STONE[5 if x + y < 33 else 3]


def shaft(x):
    """Rang de ton de la colonnette à cheval sur le bord de case, None ailleurs."""
    return {30: 5, 31: 6, 0: 5, 1: 3}.get(x)


def nef_wall(window, upper):
    """Travée gothique : colonnettes sur les bords de case, arc brisé, serveurs au fond ou vitrail de diodes."""
    def px(x, y):
        if upper and y < 4:
            return (INK, STONE[2], STONE[5], STONE[3])[y]
        k = ogive(x, y, 11, 25 if upper else -9)
        if k >= 2:
            return blades(x, y + 32 * upper) if not window else tracery(x, y) if upper else lancets(x, y)
        if k >= 0:
            return INK if k < 1 else STONE[4 if x > 15 else 1]
        if shaft(x) and (y > 7 or not upper):
            return STONE[shaft(x)]
        if k > -3:
            return STONE[(6, 4, 2)[int(-k)] if x < 16 else (5, 4, 2)[int(-k)]]
        return STONE[2] if y % 8 == 3 else STONE[3]

    img = paint(px)
    if window:  # les deux lueurs débordent d'un étage sur l'autre
        for y, tones in ((18, MAGENTA), (44, CYAN)):
            tint_near(img, 16, y - 32 * (not upper), 17, tones[2], 0.4)
    if upper:
        for y, tone in ((28, 6), (29, 4), (30, 3), (31, 0)):  # traverse : sol d'un mur bas, meneau d'un mur haut
            for x in range(3, 29):
                put_px(img, x, y, STONE[tone])
        for x in (-3, 29):  # chapiteau, à cheval sur deux cases
            bevel(img, x, 22, 6, 3, STONE[6], STONE[5], STONE[2])
        return img
    plinth(img)
    return img


def plinth(img):
    """Soubassement de pierre et bases des colonnettes."""
    for y, tone in ((25, 6), (26, 4), (27, 4), (28, 2), (29, 2), (30, 2)):
        fill_rect(img, 0, y, TILE, 1, STONE[tone])
    for x in (-4, 28):
        bevel(img, x, 26, 8, 5, STONE[6], STONE[4], STONE[2])
    fill_rect(img, 0, 31, TILE, 1, INK)


def nef_door():
    """Portail ogival : voussure soulignée d'un tube cyan, vantaux ferrés d'or, lumière par la fente."""
    def px(x, y):
        k = ogive(x, y, 10, 18)
        if k < -4 or y > 24 and k < -2:
            return STONE[shaft(x) or (2 if y % 8 == 3 else 3)]
        if k < 0:
            return (CYAN[4], CYAN[2], STONE[5], STONE[2])[int(-k)]
        if k < 1.4:
            return INK
        if x in (15, 16):
            return CYAN[4] if y > 9 else CYAN[3]
        if x in (14, 17):
            return CYAN[1]
        return NIGHT[1] if x % 4 == 1 else NIGHT[3] if x % 4 == 2 else NIGHT[2]

    base = Image.new("RGBA", (TILE, TILE), CLEAR)
    plinth(base)
    img = paint(px)
    for x in (0, 28):
        img.paste(base.crop((x, 25, x + 4, 32)), (x, 25))
    tint_near(img, 16, 16, 16, CYAN[2], 0.28)
    for y in (13, 24):
        for x, w in ((8, 5), (19, 5)):
            fill_rect(img, x, y, w, 1, GOLD[3])
            fill_rect(img, x, y + 1, w, 1, GOLD[0])
    for x in (12, 18):
        fill_rect(img, x, 18, 2, 3, GOLD[3])
        fill_rect(img, x, 20, 2, 1, GOLD[1])
    fill_rect(img, 4, 30, 24, 1, STONE[6])
    fill_rect(img, 4, 31, 24, 1, STONE[3])
    return img


def nef_roof(col, upper):
    """Couverture d'ardoises en écailles, bordée d'une balustrade de pierre."""
    def px(x, y):
        a = (y if upper else FAR, x if col == 0 else FAR, 31 - x if col == 2 else FAR)
        d = min(a)
        if d < 5:
            along = x if d == a[0] else y
            return (INK, STONE[6], STONE[5] if along % 8 not in (3, 4) else STONE[1], STONE[3], INK)[d]
        row = y // 8
        u, v = (x + row % 2 * 4) % 8, y % 8
        edge = (3, 5, 6, 7, 7, 6, 5, 3)[u]
        if v == edge:
            return INK
        if v == edge - 1:
            return STONE[2]
        return lerp_color(STONE[0], STONE[1], 0.75 if v < edge and hash2d((x + row % 2 * 4) // 8 % 4, row, 257) % 3 else 0.3)

    img = paint(px)
    if col == 3:
        pinnacle(img, 16, 27)
    return img


def pinnacle(img, cx, base):
    """Pinacle de pierre coiffé d'une antenne en croix à voyant."""
    fill_ellipse(img, cx + 4, base - 1, 9, 3, fade(INK, 150))
    s = Image.new("RGBA", img.size, CLEAR)
    bevel(s, cx - 6, base - 7, 12, 7, STONE[6], STONE[4], STONE[2])
    for y in range(base - 18, base - 7):
        half = (y - base + 19) * 5 // 11
        for x in range(cx - half, cx + half + 1):
            put_px(s, x, y, STONE[6 if x < cx - half // 3 else 4 if x < cx + half // 2 else 2])
    fill_rect(s, cx, base - 26, 1, 9, STEEL[5])
    fill_rect(s, cx - 2, base - 23, 5, 1, STEEL[5])
    fill_rect(s, cx, base - 26, 1, 1, CYAN[3])
    img.alpha_composite(add_outline(s, INK))


def server_rack():
    """Baie de serveurs à porte ogivale, large de 32 px exactement : répétée, elle forme un mur de diodes."""
    img = tree_canvas(16, 3, 51)
    s = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    fill_rect(s, 8, 1, 32, 51, INK)
    bevel(s, 9, 2, 30, 6, STONE[5], STONE[3], STONE[2])
    for x in range(12, 36, 3):
        fill_rect(s, x, 4, 2, 2, INK)
    bevel(s, 9, 9, 30, 42, STONE[5], STONE[2], STONE[1])

    def door(x, y):
        k = ogive(x - 8, y, 13, 31)
        if k < 0 or y > 46:
            return STONE[4] if -1 <= k < 0 and y <= 46 else None
        if k < 1 or y == 46:
            return INK
        slot = y % 4
        n = hash2d(x // 2, y // 4, 261)
        if slot == 0:
            return STONE[3]
        if slot == 2 and x % 2 == 0 and n % 5 < 2:
            return DIODES[n // 8 % 8]
        return STONE[1] if slot == 1 else STONE[0]

    s.alpha_composite(paint(door, TREE_W, TREE_H))
    for k in range(3):
        draw_line_px(s, 15 + k * 2, 40, 24 + k * 2, 22, fade(WHITE, 26))
    fill_rect(s, 34, 33, 1, 5, STEEL[5])
    fill_rect(s, 12, 48, 24, 1, CYAN[2])
    img.alpha_composite(s)
    return img


def column_shade(x, left, width):
    """Rang de ton d'un faisceau de colonnettes : trois fûts ronds, lumière à gauche."""
    t = (x - left) / width
    return (4, 6, 5, 3, 3, 5, 4, 3, 2, 3, 2, 1)[min(11, int(t * 12))]


COLUMN_CAPS = (  # chapiteau puis base : y, x gauche, x droit, écart de ton
    (5, 11, 36, -1), (6, 12, 35, -1), (7, 12, 35, 0), (8, 13, 34, 0), (9, 14, 33, 0), (10, 14, 33, 0), (11, 14, 33, 1),
    (44, 14, 33, 1), (45, 13, 34, 0), (46, 13, 34, -1),
)


def cabled_column():
    """Colonne gothique à chapiteau à crochets ; deux fibres lumineuses y montent en hélice."""
    img = tree_canvas(16, 4, 50)
    s = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    for y, x0, x1, light in (*COLUMN_CAPS, *((y, 15, 32, 0) for y in range(12, 44))):
        for x in range(x0, x1 + 1):
            put_px(s, x, y, STONE[max(0, min(6, column_shade(x, x0, x1 - x0 + 1) + light - (y < 15)))])
    for x in (12, 20, 28):  # crochets du chapiteau
        fill_ellipse(s, x + 3.5, 8, 3.6, 3, STONE[4 if x < 28 else 3])
        fill_ellipse(s, x + 3, 7.4, 2.4, 1.8, STONE[6 if x < 28 else 5])
        fill_rect(s, x + 3, 7, 1, 2, STONE[1])
    bevel(s, 9, 1, 30, 4, STONE[6], STONE[5], STONE[2])
    bevel(s, 10, 47, 28, 4, STONE[6], STONE[4], STONE[1])
    for phase, tones in ((0.0, CYAN), (math.pi, MAGENTA)):
        for step in range(0, 640):
            turn = phase + step * 0.02
            x, y = round(23.5 + 9.6 * math.sin(turn)), round(43 - step * 0.02 * 3.6 - phase * 0.4)
            if math.cos(turn) > -0.1 and 13 <= y <= 43:
                for k, tone in enumerate((tones[4], tones[2], tones[1], INK)):
                    put_px(s, x, y + k - 1, lerp_color(tone, INK, max(0.0, math.sin(turn) - 0.5) * 0.8))
    img.alpha_composite(add_outline(s, INK))
    glow_on_empty(img, 24, 28, 17, 22, CYAN[2], 60)
    return img


CANDLE_ROWS = ((21, (10, 16, 22, 28, 34)), (15, (13, 19, 25, 31)), (9, (16, 22, 28)))  # y des mèches, x des cierges


def candle_stand():
    """Porte-cierges à trois étages, forêt de flammes-diodes."""
    img = tree_canvas(14, 4, 50)
    s = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    for x in (23, 24):
        fill_rect(s, x, 14, 1, 34, STEEL[4 if x == 23 else 1])
    for y0, y1, left, right in ((42, 50, 13, 35), (34, 30, 11, 36), (26, 22, 14, 33)):  # pieds, puis bras des deux étages
        draw_line_px(s, 23, y0, left, y1, STEEL[3], 2)
        draw_line_px(s, 24, y0, right, y1, STEEL[1], 2)
    img.alpha_composite(add_outline(s, INK))
    for y, xs in reversed(CANDLE_ROWS):
        tier = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
        for x in xs:
            candle(tier, x, y, 9)
        bevel(tier, xs[0] - 2, y + 9, xs[-1] - xs[0] + 8, 3, GOLD[3], GOLD[1], GOLD[0])
        img.alpha_composite(add_outline(tier, INK))
    glow_on_empty(img, 24, 15, 24, 20, GOLD[2], 100)
    return img


# --- Tour : siège de HELIA ; marbre crème, or incrusté, la ville tout en bas ---

MARBLE = ramp("#494a6e #757297 #9f98b4 #c0b6c8 #dfd6da #fdf4e5")
HALF_SUN = (
    "......#......",
    "..#...#...#..",
    "...#.....#...",
    ".....###.....",
    "#...#####...#",
    ".#.#######.#.",
    "...#######...",
    ".............",
    "#############",
)


def tour_ground(variant):
    """Dalles de marbre de 32 px, une sur deux plus claire ; les veines s'arrêtent aux joints."""
    tone = lerp_color(MARBLE[2], MARBLE[3], 0.1 if variant % 2 else 0.32)
    seed = (300, 309, 302, 312)[variant]

    def px(x, y):
        if x == 31 or y == 31:
            return lerp_color(MARBLE[1], MARBLE[2], 0.4)
        if x == 0 or y == 0:
            return lerp_color(tone, MARBLE[4], 0.35)
        flow = (x * 0.7 + y * 0.5 + 17 * noise(x, y, 16, 16, seed) + 5 * noise(x, y, 4, 4, seed + 10)) % 24
        return lerp_color(tone, MARBLE[1], 0.3) if flow < 0.8 else lerp_color(tone, MARBLE[4], 0.22) if flow < 3.5 else tone

    return paint(px)


def tour_glare(img):
    """Reflet du soleil artificiel sur le marbre poli."""
    for rx, ry, col in ((14, 9, fade(GOLD[3], 70)), (11, 7, fade(GOLD[3], 110)), (7.5, 4.8, fade(GOLD[4], 190))):
        fill_ellipse(img, 16, 16, rx, ry, col)
    for y in (17, 20, 23):
        for x in range(4, 28):
            put_px(img, x, y, fade(MARBLE[2], 150))


def tour_emblem(img):
    """Demi-soleil HELIA incrusté dans la dalle."""
    stamp(img, HALF_SUN, 10, 12, {"#": MARBLE[1]})
    stamp(img, HALF_SUN, 9, 11, {"#": GOLD[1]})
    stamp(img, HALF_SUN[:7], 9, 11, {"#": GOLD[2]})
    fill_rect(img, 14, 14, 2, 1, GOLD[4])


def tour_leaves(img):
    """Feuilles d'or tombées de l'arbre sculpté."""
    for x0, y0, x1, y1 in ((4, 13, 13, 8), (17, 7, 25, 11), (9, 25, 14, 17), (28, 19, 19, 23)):
        leaf(img, x0 + 1, y0 + 2, x1 + 1, y1 + 2, 2, [fade(MARBLE[0], 110)] * 4)
        leaf(img, x0, y0, x1, y1, 2, (GOLD[0], GOLD[2], GOLD[3], GOLD[4]))


def tour_spot(img):
    """Projecteur encastré dans le sol, cerclé de laiton."""
    rings = ((13, 9, fade(GOLD[4], 60)), (10, 7, fade(GOLD[4], 92)), (7, 5, GOLD[0]), (6.4, 4.4, GOLD[2]), (5, 3.3, GOLD[4]))
    for rx, ry, col in rings:
        fill_ellipse(img, 16, 16, rx, ry, col)
    fill_ellipse(img, 15.5, 15.5, 3, 1.8, WHITE)


def cream(x, y, mask):
    """Marbre crème de la voie : joints à peine marqués, éclat oblique."""
    if x % 32 == 0 or y % 32 == 0:
        return lerp_color(MARBLE[4], MARBLE[3], 0.5)
    return MARBLE[5] if x + y in (25, 26, 27, 29) and 8 < x < 20 else lerp_color(MARBLE[4], MARBLE[5], 0.4)


def night_carpet(x, y, mask):
    """Moquette nuit : semis de losanges dorés sur un velours à deux tons."""
    u, v = (x + y // 16 * 8) % 16, y % 16
    d = abs(u - 7) + abs(v - 7)
    if d == 0:
        return GOLD[2]
    if d == 1:
        return GOLD[0]
    if d == 4:
        return NIGHT[2]
    return NIGHT[0] if (x + y) % 4 == 0 else NIGHT[1]


BLOCKS = (  # gratte-ciel vus en plongée, de l'avant vers l'arrière : x, largeur, haut du toit, bas de façade, ton
    (2, 9, 12, 29, 3), (12, 5, 20, 29, 2), (18, 7, 15, 29, 1), (26, 7, 18, 29, 2),
    (7, 6, -4, 12, 2), (14, 10, 1, 12, 1), (25, 5, -2, 12, 3), (31, 7, 3, 12, 1),
)
WINDOWS = (GOLD[2], GOLD[1], GOLD[2], CYAN[1], GOLD[1], GOLD[3], MAGENTA[1])


def skyscraper(u, v, width, height, tone, n):
    """Pixel d'un gratte-ciel de la ville basse : toit éclairé, édicule, puis façade aux fenêtres allumées."""
    roof = 2 + width // 3
    if v < roof:
        if v == roof // 2 and abs(u - width // 2) < 2:
            return RED[2] if tone == NIGHT[3] and u == width // 2 else INK
        return lerp_color(tone, NIGHT[4], 0.35 if v == 0 or u == 0 else 0.15 if v == roof - 1 else 0)
    if u == width - 1:
        return INK
    if (v - roof) % 2 and u % 2 and n % 9 < 5:
        return WINDOWS[n // 9 % 7]
    return lerp_color(lerp_color(NIGHT[0], tone, 0.35), INK, 0.4 if v > roof + (height - roof) * 0.7 else 0)


def city_below(x, y, mask, frame):
    """Le vide : loin en bas, les toits et les fenêtres de la ville ; les phares filent dans les rues."""
    for yy in (y - TILE, y):  # les tours du premier plan dépassent sur la case du dessus
        for x0, width, top, base, tone in BLOCKS:
            u = (x - x0) % TILE
            if u < width and top <= yy < base:
                return skyscraper(u, yy - top, width, base - top, NIGHT[tone], hash2d(x, yy % TILE, 613 + tone))
    lane, street = round(frame * 16 / 3), y % 16
    if street == 14 and (x - lane) % 16 in (3, 4):
        return GOLD[4]
    if street == 15 and (x + lane) % 16 in (11, 12):
        return RED[2]
    return lerp_color(INK, GOLD[0], 0.75 if street in (13, 14) else 0.3 if street in (12, 15) else 0.12)


def tower_side(x, y, mask, frame):
    """Tranche de dalle dorée puis façade de la Tour qui plonge, étages allumés de plus en plus petits."""
    if y < 2:
        return MARBLE[3 - 2 * y]
    if y == 2:
        return GOLD[2]
    if y % 2:
        return INK
    lit = hash2d(x // 3, y, 277) % 3 and x % 3 < 2
    return lerp_color(GOLD[2 if y < 6 else 1] if lit else NIGHT[2], INK, y * 0.06)


TOWERS = (  # immeubles vus de la baie, de l'avant vers le fond : x, largeur, sommet (l'étage bas commence à 32), plan
    (4, 6, 43, 0), (13, 5, 38, 0), (22, 6, 41, 0), (9, 5, 36, 1), (17, 6, 34, 1),
    (12, 5, 12, 2), (4, 5, 17, 2), (22, 6, 15, 2), (8, 5, 21, 3), (17, 6, 19, 3),
)


def bay(x, y):
    """Baie de la Tour, haute de deux étages : le Voile violet rosi par les enseignes, puis les immeubles allumés."""
    for x0, width, top, plan in TOWERS:
        if x0 <= x < x0 + width and y >= top:
            wall = (NIGHT[0], NIGHT[1], lerp_color(NIGHT[1], VIOLET[0], 0.5), VIOLET[0])[plan]
            if y == top:
                return lerp_color(wall, MAGENTA[2], 0.45)
            n = hash2d(x, y // 2, 283) % 8
            if (x - x0) % 2 == 1 and y % 2 == 0 and x < x0 + width - 1 and n < 5 - plan // 2:
                return (GOLD[3], GOLD[2], CYAN[2], GOLD[2], ORANGE[2])[n] if plan < 2 else (GOLD[2], GOLD[1], CYAN[1])[n % 3]
            return wall
    band = y + round(1.4 * math.sin(x * math.tau / 32))
    return NIGHT[1] if band < 9 else VIOLET[0] if band < 13 else lerp_color(VIOLET[0], MAGENTA[1], 0.35 if band < 16 else 0.7)


def tour_wall(window, upper):
    """Marbre crème à filets d'or : baie sur la ville, ou panneau art déco au soleil de HELIA."""
    def px(x, y):
        if upper and y < 4:
            return (INK, MARBLE[1], GOLD[3], GOLD[1])[y]
        if x < 2:
            return (GOLD[1], MARBLE[5])[x]
        if x == 31:
            return MARBLE[2]
        return MARBLE[5 if y < 12 and upper else 4]

    img = paint(px)
    if upper:
        for y, col in ((28, GOLD[3]), (29, GOLD[1]), (30, MARBLE[2]), (31, MARBLE[1])):
            fill_rect(img, 0, y, TILE, 1, col)
    else:
        plinth_tones = (MARBLE[5], MARBLE[3], MARBLE[3], MARBLE[2], MARBLE[2], GOLD[2], GOLD[0], MARBLE[0], INK)
        for k, col in enumerate(plinth_tones):
            fill_rect(img, 0, 23 + k, TILE, 1, col)
    y0, y1 = (6, 26) if upper else (2, 21)
    if window:
        fill_rect(img, 2, y0 - 1, 28, y1 - y0 + 3, INK)
        bevel(img, 3, y0, 26, y1 - y0 + 1, GOLD[3], GOLD[1], GOLD[1])
        for y in range(y0 + 1, y1):
            for x in range(4, 28):
                put_px(img, x, y, bay(x, y + 32 * (not upper)))
                if (x + y) % 32 in (9, 10, 12):
                    put_px(img, x, y, fade(WHITE, 38))
        for x in (11, 20):
            fill_rect(img, x, y0 + 1, 1, y1 - y0 - 1, GOLD[2])
        return img
    for inset, col in enumerate((MARBLE[3], GOLD[2], MARBLE[5], MARBLE[4])):
        for y in range(y0 + inset, y1 - inset + 1):
            step = max(0, 2 - (y - y0) // 2) * 2 if upper else 0  # épaules en gradins
            fill_rect(img, 6 + inset + step, y, 20 - 2 * inset - 2 * step, 1, col)
    if upper:
        tint_near(img, 16, 16, 9, GOLD[4], 0.7)
        tour_emblem(img)
        return img
    for y in range(y0 + 3, y1 - 2):  # marbre poli : moitié haute dans la lumière
        for x in range(9, 23):
            if x + y < 25 or x + y in (27, 28):
                put_px(img, x, y, MARBLE[5])
    return img


def tour_door():
    """Ascenseur doré : soleil gravé sur les deux vantaux, voyant d'étage."""
    img = Image.new("RGBA", (TILE, TILE), MARBLE[4])
    bevel(img, 0, 0, 32, 32, MARBLE[5], MARBLE[4], MARBLE[2])
    fill_rect(img, 2, 0, 28, 32, INK)
    bevel(img, 3, 1, 26, 31, GOLD[4], GOLD[2], GOLD[0])
    fill_rect(img, 5, 2, 22, 5, INK)
    stamp(img, ("..#..", ".###.", "#####"), 14, 3, {"#": GOLD[4]})
    for x in (7, 10, 21, 24):
        fill_rect(img, x, 4, 1, 1, GOLD[1])
    fill_rect(img, 5, 8, 22, 23, INK)
    for y in range(9, 31):
        for x in range(6, 26):
            dx, dy = x - 15.5, 31 - y
            ray = math.atan2(dy, dx) / math.pi * 13
            r = math.hypot(dx, dy)
            tone = 4 if r < 5 else 1 if r < 6.4 else 3 if ray % 1 < 0.42 else 2
            put_px(img, x, y, lerp_color(GOLD[tone], GOLD[1], max(0.0, (x - 18) * 0.06)))
    fill_rect(img, 15, 9, 1, 22, GOLD[0])
    fill_rect(img, 16, 9, 1, 22, GOLD[4])
    fill_rect(img, 5, 31, 22, 1, GOLD[3])
    return img


def tour_roof(col, upper):
    """Plafond art déco : éventails d'or éteint sur nuit, rive crème et or."""
    def px(x, y):
        d = min(y if upper else FAR, x if col == 0 else FAR, 31 - x if col == 2 else FAR)
        if d < 5:
            return (INK, MARBLE[5], MARBLE[3], GOLD[2], INK)[d]
        row = y // 8
        u, v = (x + row % 2 * 8) % 16 - 7.5, 8 - y % 8
        r = math.hypot(u, v)
        if r > 8.2:  # la pointe entre deux éventails appartient à la rangée du dessous
            r = math.hypot(8 - abs(u), v + 8)
        return lerp_color(NIGHT[0], GOLD[0], 0.5) if int(r + 0.5) in (2, 5, 8) else NIGHT[0]

    img = paint(px)
    if col == 3:
        emblem(img, 16, 24)
    return img


def emblem(img, cx, base):
    """Enseigne HELIA : demi-soleil d'or massif à rayons sur sa barre."""
    fill_ellipse(img, cx + 3, base + 1, 13, 3, fade(INK, 150))
    s = Image.new("RGBA", img.size, CLEAR)
    for k in range(7):
        a = math.pi * k / 6
        (xa, ya), (xb, yb) = ((round(cx + math.cos(a) * rx), round(base - 4 - math.sin(a) * ry)) for rx, ry in ((9, 9), (12, 13)))
        draw_line_px(s, xa, ya, xb, yb, GOLD[3 if math.cos(a) < 0.3 else 2])
    for y in range(base - 11, base - 3):
        for x in range(cx - 8, cx + 8):
            r = math.hypot(x + 0.5 - cx, base - 3.5 - y)
            if r < 7.2:
                put_px(s, x, y, GOLD[4 if x - cx + base - y < 5 and r < 6 else 3 if x < cx + 2 else 2])
    bevel(s, cx - 12, base - 3, 24, 4, GOLD[4], GOLD[2], GOLD[0])
    img.alpha_composite(add_outline(s, INK))


def light_column():
    """Colonne de marbre à fente lumineuse et bagues d'or ; socle de 32 px, elle se répète en colonnade."""
    img = tree_canvas(16, 3, 51)
    s = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    tones = (3, 4, 5, 5, 4, 4, 4, 4, 3, 3, 3, 2, 2, 2, 1, 1)
    for y in range(4, 47):
        for x in range(14, 34):
            put_px(s, x, y, MARBLE[tones[(x - 14) * 16 // 20]])
    for k, col in enumerate((MARBLE[3], GOLD[3], GOLD[4], WHITE, WHITE, GOLD[4], GOLD[3], MARBLE[1])):
        fill_rect(s, 19 + k, 13, 1, 28, col)
    for y in (8, 43):
        bevel(s, 13, y, 22, 3, GOLD[4], GOLD[2], GOLD[0])
    bevel(s, 10, 1, 28, 5, WHITE, MARBLE[4], MARBLE[1])
    bevel(s, 11, 46, 26, 3, MARBLE[5], MARBLE[4], MARBLE[1])
    bevel(s, 9, 48, 30, 3, MARBLE[5], MARBLE[3], MARBLE[0])
    img.alpha_composite(add_outline(s, INK))
    glow_on_empty(img, 23, 26, 18, 25, GOLD[2], 90)
    return img


def white_tree():
    """Arbre sculpté dans le marbre : ramure étalée, bouquets de feuilles d'or aux nœuds et au bout des branches."""
    rng = random.Random(15)
    img = tree_canvas(16, 4, 50)
    wood = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    tips = []

    def branch(x, y, angle, length, thick):
        x1, y1 = x + math.cos(angle) * length, y - math.sin(angle) * length * 0.86
        draw_line_px(wood, round(x), round(y), round(x1), round(y1), MARBLE[5 if angle > 1.5 else 4 if angle > 0.9 else 3], thick)
        if thick == 1:
            tips.append((round(x1), round(y1) + 2 * (length >= 6)))
        if length >= 6:
            for turn in (-0.6, 0.6) if length > 11 else (-0.7, 0.02, 0.7):
                branch(x1, y1, angle + turn * rng.uniform(0.85, 1.15), length * rng.uniform(0.66, 0.8), max(1, thick - 1))

    branch(23.5, 43, 1.58, 15, 3)
    img.alpha_composite(add_outline(wood, INK))
    crown = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    for x, y in sorted(tips, key=lambda tip: tip[1]):
        stamp(crown, (".ab.", "abbc", "bbcc", ".cd."), x - 2, y - 2, {"a": GOLD[4], "b": GOLD[3], "c": GOLD[2], "d": GOLD[1]})
    img.alpha_composite(add_outline(crown, fade(INK, 200)))
    s = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    bevel(s, 10, 42, 28, 3, WHITE, MARBLE[4], MARBLE[2])
    bevel(s, 11, 45, 26, 6, MARBLE[4], MARBLE[3], MARBLE[1])
    fill_rect(s, 11, 46, 26, 1, GOLD[2])
    img.alpha_composite(add_outline(s, INK))
    return img


def topiary():
    """Buis taillé en boule dans une jardinière haute, liseré d'or éclairé."""
    img = tree_canvas(13, 4, 50)
    s = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    for y in range(31, 51):
        inset = (y - 31) // 6
        for x in range(13 + inset, 35 - inset):
            k = (x - 13 - inset) / (22 - 2 * inset)
            put_px(s, x, y, MARBLE[5 if k < 0.12 else 4 if k < 0.5 else 3 if k < 0.75 else 2 if k < 0.92 else 1])
    bevel(s, 12, 29, 24, 4, WHITE, MARBLE[5], MARBLE[2])
    fill_rect(s, 13, 33, 22, 1, GOLD[2])
    img.alpha_composite(add_outline(s, INK))
    ball = Image.new("RGBA", (TREE_W, TREE_H), CLEAR)
    for y in range(4, 32):
        for x in range(9, 39):
            dx, dy = (x + 0.5 - 24) / 13, (y + 0.5 - 17.5) / 13
            leaf_id = hash2d(x // 2, (y + x // 2 % 2) // 2, 291)
            if math.hypot(dx, dy) < 0.94 + leaf_id % 3 * 0.04:
                light = 2.4 - dx * 1.2 - dy * 1.5 + (leaf_id // 4 % 3 - 1) * 0.5
                put_px(ball, x, y, FOLIAGE[max(0, min(3, int(light)))])
    img.alpha_composite(add_outline(ball, INK))
    return img


THEMES = {
    "quai": {
        "ground": quai_ground,
        "decor": (quai_puddle, quai_cable, quai_drain, quai_parcel),
        "path": {
            "ground": WET[2], "surface": quai_asphalt, "lip": 2, "cut": 6, "inner": True,
            "rings": [fade(GOLD[1], 50), fade(GOLD[1], 130), studded(GOLD[2], GOLD[4]), studded(GOLD[2], GOLD[3]),
                      fade(GOLD[1], 130), fade(GOLD[1], 50)],
        },
        "water": {"surface": harbor, "face": quay_face, "depth": 9, "curb": (CONCRETE[3], CONCRETE[4], CONCRETE[0])},
        "second": {
            "ground": WET[0], "surface": quai_grating, "lip": 1, "cut": 0, "inner": False,
            "rings": [fade(INK, 255), STEEL[3], STEEL[2], STEEL[0]],
        },
        "roof": quai_roof, "wall": quai_wall, "door": quai_door, "screen": CYAN,
        "trees": (container_stack, drums_and_reel, floodlight),
    },
    "neons": {
        "ground": neons_ground,
        "decor": (neons_puddle, neons_manhole, neons_flyers, neons_cables),
        "path": {
            "ground": PAVE[1], "surface": neons_slabs, "lip": 2, "cut": 6, "inner": True,
            "rings": [fade(CYAN[1], 50), fade(CYAN[1], 130), studded(CYAN[2], CYAN[4]), studded(CYAN[3], CYAN[4]),
                      fade(CYAN[1], 140), fade(CYAN[1], 60)],
        },
        "water": {"surface": canal, "face": canal_face, "depth": 9, "curb": (KERB[1], KERB[3], KERB[0])},
        "second": {
            "ground": PAVE[0], "surface": sidewalk, "lip": 1, "cut": 3, "inner": False,
            "rings": [fade(INK, 255), KERB[4], KERB[3], KERB[1], KERB[0]],
        },
        "roof": neons_roof, "wall": neons_wall, "door": neons_door, "screen": MAGENTA,
        "trees": (holo_tree, charger, morris_column),
    },
    "metro": {
        "ground": metro_ground,
        "decor": (metro_puddle, metro_tickets, metro_vent, metro_chalk),
        "path": {
            "ground": SLATE[1], "surface": tactile, "lip": 2, "cut": 5, "inner": True,
            "rings": [fade(INK, 90), fade(ENAMEL[1], 90), studded(ENAMEL[4], WHITE), studded(ENAMEL[4], WHITE), CLAY[0]],
        },
        "water": {"surface": rail_bed, "face": platform_face, "depth": 9, "curb": (SLATE[4], ENAMEL[3], SLATE[0])},
        "second": {
            "ground": SLATE[0], "surface": platform_tile, "lip": 1, "cut": 0, "inner": False,
            "rings": [fade(SLATE[0], 255), ENAMEL[1], ENAMEL[0]],
        },
        "roof": metro_roof, "wall": metro_wall, "door": metro_door, "screen": GOLD,
        "trees": (tiled_pillar, rubble, cabled_pillar),
    },
    "hopital": {
        "ground": hopital_ground,
        "decor": (hopital_puddle, hopital_xray, hopital_pills, hopital_mask),
        "path": {
            "ground": LINO[1], "surface": hopital_lane, "lip": 2, "cut": 7, "inner": True,
            "rings": [fade(VIOLET[1], 70), fade(VIOLET[1], 150), VIOLET[2], VIOLET[3], VIOLET[2],
                      fade(VIOLET[1], 130), fade(VIOLET[2], 50), fade(INK, 0), fade(AQUA[2], 200)],
        },
        "water": {"surface": flood, "face": flood_face, "depth": 9, "curb": (LINO[0], PLASTER[2], PLASTER[0])},
        "second": {
            "ground": LINO[0], "surface": clinic_tiles, "lip": 1, "cut": 0, "inner": False,
            "rings": [fade(LINO[0], 255), PLASTER[3], AQUA[2], AQUA[1]],
        },
        "roof": hopital_roof, "wall": hopital_wall, "door": hopital_door, "screen": GREEN + [WHITE],
        "trees": (folding_screen, medicine_cabinet, plant_under_lamp),
    },
    "nef": {
        "ground": nef_ground,
        "decor": (nef_light, nef_tomb, nef_cables, nef_candles),
        "path": {
            "ground": STONE[1], "surface": lambda x, y, mask: AZURE[0], "lip": 2, "cut": 8, "inner": True,
            "rings": [fade(AZURE[1], 90), fade(AZURE[1], 190), AZURE[3], studded(AZURE[4], WHITE), AZURE[2], AZURE[0],
                      AZURE[1], AZURE[0], fibre(AZURE[1], 13), AZURE[0], AZURE[0], fibre(AZURE[2], 22),
                      AZURE[0], AZURE[0], AZURE[1], AZURE[1]],
        },
        "water": {"surface": coolant, "face": coolant_face, "depth": 9, "curb": (STONE[3], STONE[5], COOLANT[1])},
        "second": {
            "ground": STONE[0], "surface": onyx(), "lip": 1, "cut": 4, "inner": False,
            "rings": [fade(INK, 255), GOLD[2], GOLD[0], INK],
        },
        "roof": nef_roof, "wall": nef_wall, "door": nef_door, "screen": VIOLET,
        "trees": (server_rack, cabled_column, candle_stand),
    },
    "tour": {
        "ground": tour_ground,
        "decor": (tour_glare, tour_emblem, tour_leaves, tour_spot),
        "path": {
            "ground": lerp_color(MARBLE[2], MARBLE[3], 0.2), "surface": cream, "lip": 2, "cut": 7, "inner": True,
            "rings": [fade(MARBLE[1], 90), fade(GOLD[0], 170), GOLD[2], studded(GOLD[3], WHITE), GOLD[1], fade(MARBLE[3], 200),
                      fade(INK, 0), fade(INK, 0), fade(GOLD[2], 190)],
        },
        "water": {"surface": city_below, "face": tower_side, "depth": 9, "curb": (MARBLE[3], GOLD[2], GOLD[0])},
        "second": {
            "ground": MARBLE[1], "surface": night_carpet, "lip": 1, "cut": 0, "inner": False,
            "rings": [fade(MARBLE[1], 255), GOLD[0], GOLD[2], NIGHT[0], NIGHT[2], NIGHT[0]],
        },
        "roof": tour_roof, "wall": tour_wall, "door": tour_door, "screen": GOLD,
        "trees": (light_column, white_tree, topiary),
    },
}


def build_tileset(theme):
    """Feuille 512×288 d'un thème, une case par tuile (disposition lue par engine/world/map_view.gd)."""
    sheet = Image.new("RGBA", (16 * TILE, 9 * TILE), CLEAR)

    def put(col, row, img):
        sheet.paste(img, (col * TILE, row * TILE))

    for v in range(4):
        put(v, 0, theme["ground"](v))
        decorated = theme["ground"](v)
        theme["decor"][v](decorated)
        put(7 + v, 0, decorated)
    put(6, 0, parasite_base(theme["ground"](1)))
    for mask in range(16):
        put(mask, 1, edged_tile(mask, theme["path"]))
        put(mask, 8, edged_tile(mask, theme["second"]))
        for frame in range(3):
            put(mask, 2 + frame, water_tile(mask, frame, theme["water"]))
    for v in range(2):
        put(v, 5, parasite_overlay(v))
    for row in (6, 7):
        for col in range(4):
            put(col, row, theme["roof"](col, row == 7))
        for window in (False, True):
            put(4 + window, row, theme["wall"](window, row == 7))
    put(6, 6, theme["door"]())
    put(7, 6, terminal(theme["ground"](1), theme["screen"]))
    return sheet


def build_trees(theme):
    """Feuille 144×56 des trois obstacles hauts d'un thème."""
    sheet = Image.new("RGBA", (3 * TREE_W, TREE_H), CLEAR)
    for i, tree in enumerate(theme["trees"]):
        sheet.paste(tree(), (i * TREE_W, 0))
    return sheet


def build_all(root: str) -> None:
    """Écrit les deux feuilles de chaque thème dans assets/tilesets/."""
    out = os.path.join(root, "assets", "tilesets")
    os.makedirs(out, exist_ok=True)
    for name, theme in THEMES.items():
        build_tileset(theme).save(os.path.join(out, f"{name}.png"))
        build_trees(theme).save(os.path.join(out, f"{name}_trees.png"))


if __name__ == "__main__":
    build_all(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
