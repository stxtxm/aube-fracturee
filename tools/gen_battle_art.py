"""Fonds de combat, effets visuels et écran titre : nuit néon, plans de profondeur, brume et reflets."""

import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw

from art_common import (
    CONCRETE, CORAL, CYAN, GOLD, GREEN, INK, MAGENTA, NIGHT, ORANGE, RED, RUST, SKIN_LIGHT, STEEL, VIOLET, WHITE,
    add_outline, draw_line_px, fill_ellipse, fill_rect, glow_on_empty, hash2d, lerp_color, poly, put_px, ramp, rgba,
    strip, tint_near,
)

HERE = os.path.dirname(os.path.abspath(__file__))
CLEAR = (0, 0, 0, 0)


# ---------------------------------------------------------------- Bruit, tramage, palette
# Les images se composent en flottants (h, l, 3) puis repassent par la palette partagée : les lueurs et la
# brume restent douces à calculer, le résultat reste du pixel art aux couleurs comptées.

def rnd(x, y, seed):
    """Hasard reproductible 0..1 aux coordonnées entières (nombres ou tableaux)."""
    return hash2d(x, y, seed) / 0xFFFFFFFF


def noise(u, v, seed, octaves=4):
    """Bruit fractal lissé 0..1 aux coordonnées réelles (u, v)."""
    total, amp = 0.0, 0.5
    for k in range(octaves):
        iu, iv = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
        fu, fv = u - iu, v - iv
        fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
        top = rnd(iu, iv, seed + k) * (1 - fu) + rnd(iu + 1, iv, seed + k) * fu
        low = rnd(iu, iv + 1, seed + k) * (1 - fu) + rnd(iu + 1, iv + 1, seed + k) * fu
        total = total + amp * (top * (1 - fv) + low * fv)
        u, v, amp = u * 2.03 + 17.1, v * 2.03 + 9.7, amp * 0.5
    return total / (1 - 0.5 ** octaves)


def bayer(h, w):
    """Seuils de tramage ordonné 4x4, 0..1."""
    cell = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])
    return (np.tile(cell, (h // 4 + 1, w // 4 + 1))[:h, :w] + 0.5) / 16


def rgb(color):
    return np.array(color[:3], np.float32) / 255


def mix(a, b, t):
    return lerp_color(a, b, t)


def grade(value, stops, soft=0.3):
    """Valeur 0..1 → dégradé d'une rampe ; tramage étroit, car un large damier scintille aux échelles non entières."""
    pos = np.clip(value, 0, 1) * (len(stops) - 1)
    low = np.floor(pos)
    edge = np.clip((pos - low - 0.5) / soft + 0.5, 0, 0.999)
    index = (low + (edge > bayer(*value.shape))).astype(int).clip(0, len(stops) - 1)
    return np.array([rgb(s) for s in stops])[index]


def oklab(c):
    """sRGB 0..1 → OKLab, où les distances suivent l'œil."""
    c = np.where(c <= 0.04045, c / 12.92, ((np.maximum(c, 0) + 0.055) / 1.055) ** 2.4)
    lms = np.cbrt(c @ np.array([[0.4122, 0.2119, 0.0883], [0.5363, 0.6807, 0.2817], [0.0514, 0.1074, 0.6300]]))
    return lms @ np.array([[0.2105, 1.9780, 0.0259], [0.7936, -2.4286, 0.7828], [-0.0041, 0.4506, -0.8087]])


# Du ciel de nuit au cœur du faux soleil, sans jamais passer par le gris.
DUSK = [
    INK, NIGHT[0], NIGHT[1], VIOLET[0], mix(VIOLET[0], MAGENTA[0], 0.55), mix(MAGENTA[0], MAGENTA[1], 0.35),
    mix(MAGENTA[1], RED[1], 0.45), mix(RED[1], GOLD[1], 0.6), GOLD[1], mix(GOLD[1], GOLD[2], 0.55), GOLD[2], GOLD[3], GOLD[4],
]


TEAL = [mix(c, g, 0.5) for c, g in zip(CYAN, GREEN)]  # soubassements et portes d'hôpital
PEACH = mix(GOLD[4], MAGENTA[3], 0.35)
CREAM = [  # marbre de la Tour sous le faux soleil
    STEEL[2], mix(STEEL[2], STEEL[3], 0.55), mix(STEEL[3], MAGENTA[3], 0.14), mix(STEEL[3], MAGENTA[3], 0.28), mix(STEEL[3], PEACH, 0.6), PEACH,
]


def half_tones(ramps):
    """Tons d'une liste de rampes et demi-tons entre voisins."""
    tones = {c for r in ramps for c in r} | {mix(a, b, 0.5) for r in ramps for a, b in zip(r, r[1:])}
    return np.array([rgb(c) for c in sorted(tones)])


def _shared_palette():
    """Rampes de art_common et leurs demi-tons."""
    ramps = [[INK] + r for r in (NIGHT, CONCRETE, RUST, CYAN, MAGENTA, VIOLET, GOLD, RED, GREEN, ORANGE, CORAL)]
    ramps += [STEEL, DUSK, [NIGHT[2], VIOLET[1]], [WHITE]]
    return half_tones(ramps)


HUE = np.array([1.0, 1.9, 1.9])  # une teinte fausse se voit plus qu'un écart de clarté
PALETTE = _shared_palette()


def quantize(img, soft=0.25, accent=None):
    """Ramène l'image à la palette partagée (et à la rampe propre du lieu) ; tramage dans les dégradés seulement."""
    tones = PALETTE if accent is None else np.vstack([PALETTE, half_tones([accent])])
    tones_lab = oklab(tones) * HUE
    img = np.clip(img, 0, 1)
    lab = oklab(img).reshape(-1, 3) * HUE
    norm = (tones_lab ** 2).sum(1)

    def nearest(c):
        return np.argmin(norm - 2 * c @ tones_lab.T, 1)

    first = nearest(lab)
    err = lab - tones_lab[first]
    second = nearest(lab + err)
    axis = tones_lab[second] - tones_lab[first]
    share = (err * axis).sum(1) / np.maximum((axis ** 2).sum(1), 1e-9)
    share[np.abs(axis[:, 1:] / HUE[1:]).max(1) > 0.045] = 0  # deux teintes éloignées feraient des mouchetures
    share = np.clip((share - 0.5) / soft + 0.5, 0, 1).reshape(img.shape[:2])
    ridge = np.zeros(img.shape[:2])
    for axis_ in (0, 1):
        step = np.abs(np.diff(img, axis=axis_)).max(-1)
        ridge = np.maximum(ridge, np.pad(step, [(0, 1), (0, 0)] if axis_ == 0 else [(0, 0), (0, 1)]))
        ridge = np.maximum(ridge, np.pad(step, [(1, 0), (0, 0)] if axis_ == 0 else [(0, 0), (1, 0)]))
    slope = (ridge > 0.001) & (ridge < 0.09)  # ni sur les aplats, ni sur les détails
    pick = np.where(((share > bayer(*img.shape[:2])) & slope).ravel(), second, first)
    return tones[pick].reshape(img.shape)


# ---------------------------------------------------------------- Calques et lumière

def layer(w, h):
    img = Image.new("RGBA", (w, h), CLEAR)
    return img, ImageDraw.Draw(img)


def over(img, top):
    """Pose un calque RGBA sur l'image."""
    top = np.asarray(top, np.float32) / 255
    alpha = top[..., 3:]
    img[:] = img * (1 - alpha) + top[..., :3] * alpha


def screen(img, color, amount):
    """Ajoute de la lumière sans jamais brûler la couleur (fusion « écran »)."""
    img[:] = 1 - (1 - img) * (1 - rgb(color) * np.clip(amount, 0, 1)[..., None])


def haze(img, color, amount):
    """Fond l'image vers une couleur de brume."""
    img[:] = img + (rgb(color) - img) * np.clip(amount, 0, 1)[..., None]


def grid(img):
    y, x = np.mgrid[0:img.shape[0], 0:img.shape[1]].astype(np.float32)
    return x + 0.5, y + 0.5


def spill(color):
    """Couleur d'une lueur, plus saturée que sa source, pour ne jamais virer au gris sur le violet."""
    return tuple(round(255 * (c / 255) ** 1.6) for c in color[:3])


def glow(img, cx, cy, rx, ry, color, strength, power=2.0):
    """Halo elliptique ; le vert s'éteint avant le rouge et le bleu : l'or finit en magenta et le cyan en bleu, jamais en brun."""
    x, y = grid(img)
    reach = strength * np.clip(1 - np.hypot((x - cx) / rx, (y - cy) / ry), 0, 1) ** power
    vivid = 1 - min(color[:3]) / max(color[:3])
    fade = np.stack([reach, reach ** (1 + 0.8 * vivid), reach], -1)
    img[:] = 1 - (1 - img) * (1 - rgb(color) * np.clip(fade, 0, 1))


def mirrored(img, amount):
    """Assombrit un reflet en gardant sa teinte : l'or tire vers l'orangé, le reste vers le bleu, rien vers le gris."""
    yellow = img[..., :2].min(-1) - img[..., 2]
    golden = np.clip(1.5 * yellow / np.maximum(img.max(-1), 0.05) + 0.6, 0, 1)[..., None]
    out = img * (np.array([0.84, 0.88, 1.0]) + np.array([0.16, -0.12, -0.54]) * golden) * np.asarray(amount)[..., None]
    grey = out.mean(-1, keepdims=True)
    return np.maximum(grey + (out - grey) * 1.3, 0)


def to_image(img):
    return Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)).convert("RGBA")


# ---------------------------------------------------------------- Lettrage des enseignes
# Colonnes de bits, bit 0 en haut.
FONT_5X7 = {
    "A": "7E1111117E", "B": "7F49494936", "C": "3E41414122", "D": "7F4141413E", "E": "7F49494941", "F": "7F09090901",
    "G": "3E4149497A", "H": "7F0808087F", "I": "417F41", "K": "7F08142241", "L": "7F40404040", "M": "7F020C027F",
    "N": "7F0408107F", "O": "3E4141413E", "P": "7F09090906", "R": "7F09192946", "S": "4649494931", "T": "01017F0101",
    "U": "3F4040403F", "V": "1F2040201F", "X": "6314081463", "Z": "6151494543", "0": "3E5149453E", "1": "427F40",
    "2": "4261514946", "4": "1814127F10", "6": "3C4A494930", "7": "0171090503", ":": "24", "+": "08083E0808",
    "/": "2010080402", "-": "080808", " ": "0000",
}
FONT_3X5 = {
    "A": "1E051E", "B": "1F150A", "C": "0E1111", "D": "1F110E", "E": "1F1511", "F": "1F0501", "G": "0E111D",
    "H": "1F041F", "I": "1F", "L": "1F1010", "N": "1F02041F", "O": "1F111F", "P": "1F0502", "R": "1F051A",
    "S": "121509", "T": "011F01", "U": "1F101F", "V": "0F100F", "X": "1B041B", "0": "1F111F", "1": "021F",
    "2": "191512", "4": "07041F", "6": "1F151D", "7": "01011F", "+": "040E04", "/": "180403", ":": "0A", "-": "040404", " ": "0000",
}


def text(img, x, y, word, color, font=FONT_5X7, vertical=False):
    """Écrit un mot en police matricielle, à l'horizontale ou en enseigne verticale."""
    rows = 7 if font is FONT_5X7 else 5
    for char in word:
        columns = bytes.fromhex(font[char])
        for cx, bits in enumerate(columns):
            for cy in range(rows):
                if bits >> cy & 1:
                    put_px(img, x + cx, y + cy, color)
        x, y = (x, y + rows + 1) if vertical else (x + len(columns) + 1, y)


# ---------------------------------------------------------------- Ciel, ville et eau
def veil(w, h, horizon, sun, near, far, seed, stops=DUSK):
    """Le Voile vu d'en bas : un plafond de nuages en perspective, éclairé par en dessous."""
    x, y = grid(np.zeros((h, w)))
    depth = 52.0 / (np.maximum(horizon - y, 0) + 9)
    u, v = (x - sun[0]) * depth / 30, depth * 7
    warp = noise(u * 0.7 + 3, v * 0.7, seed + 80, 3) - 0.5
    u, v = u + warp * 1.6, v + warp * 1.2
    body = noise(u, v, seed, 5)
    relief = np.clip((body - noise(u + (x - sun[0]) / 1370, v + 0.28, seed, 5)) * 3.2 + 0.5, 0, 1)
    fade = np.clip((horizon - y) / 40, 0, 1)
    relief = 0.5 + (relief - 0.5) * fade
    reach = np.hypot((x - sun[0]) / 1.35, y - sun[1])
    light = far * np.exp(-reach / 190) * (0.16 + 0.52 * relief * np.clip((body - 0.32) * 2.2, 0, 1))
    return grade(0.05 + light + near * np.exp(-reach / 62) * (0.30 + 0.35 * relief), stops)


WINDOWS = [GOLD[3], GOLD[2], GOLD[2], ORANGE[2], CYAN[3], CYAN[2], MAGENTA[3]]
NEONS = [CYAN[2], MAGENTA[2], VIOLET[2], MAGENTA[3]]


def rooftop(d, rng, x, y, w, face, side, edge):
    """Édicules de toiture : château d'eau, climatiseurs, antennes."""
    for _ in range(rng.randint(0, 2)):
        ax = rng.randint(x, x + w - 1)
        d.line([ax, y - rng.randint(4, 11), ax, y], fill=face)
    if w < 10:
        return
    rx = rng.randint(x + 1, x + w - 7)
    if rng.random() < 0.4:
        d.rectangle([rx, y - 6, rx + 4, y - 3], fill=side)
        d.line([rx, y - 6, rx + 4, y - 6], fill=edge)
        d.line([rx, y - 2, rx, y], fill=side)
        d.line([rx + 4, y - 2, rx + 4, y], fill=side)
    else:
        d.rectangle([rx, y - 3, rx + 5, y], fill=side)
        d.line([rx, y - 3, rx + 5, y - 3], fill=face)


def windows(d, rng, x0, y0, x1, y1, cell, lit, face, pane):
    """Fenêtres d'une façade : grille de bureaux, points épars ou bandeaux vitrés."""
    cw, ch, gap = cell
    color, style = rng.choice(WINDOWS), rng.choice(("grille", "bandeau", "colonnes"))
    columns = {wx: rng.random() < lit * 1.6 for wx in range(x0, x1 - cw + 2, cw + 1)}
    for wy in range(y0, y1 - ch + 1, ch + gap):
        run = rng.random() < lit * 1.3
        for wx, column_lit in columns.items():
            if rng.random() < 0.28:
                run = rng.random() < lit * 1.3
            on = {"grille": rng.random() < lit, "bandeau": run, "colonnes": column_lit and rng.random() < 0.75}[style]
            tone = color if rng.random() < 0.88 else rng.choice(WINDOWS)
            fill = (tone if rng.random() < 0.6 else mix(face, tone, 0.45)) if on else pane
            d.rectangle([wx, wy, wx + cw - 1, wy + ch - 1], fill=fill)


def tower_block(d, rng, x, base, w, h, tones, cell, lit, sun_x):
    """Un immeuble : face, flanc à l'ombre, gradin, toiture, fenêtres et parfois un filet de néon."""
    face, side, edge, pane = tones
    lit_left = x + w / 2 > sun_x
    flank = max(1, w // 4)
    top = base - h
    d.rectangle([x, top, x + w - 1, base], fill=face)
    d.rectangle([x + w - flank, top, x + w - 1, base] if lit_left else [x, top, x + flank - 1, base], fill=side)
    d.line([x, top, x + w - 1, top], fill=edge)
    border = x if lit_left else x + w - 1
    d.line([border, top, border, base], fill=edge)
    roof_x, roof_y, roof_w = x, top, w
    if w > 12 and rng.random() < 0.6:
        inset = rng.randint(2, w // 4)
        roof_x, roof_y, roof_w = x + inset, top - rng.randint(4, 6 + h // 5), w - 2 * inset
        d.rectangle([roof_x, roof_y, roof_x + roof_w - 1, top - 1], fill=face)
        d.line([roof_x, roof_y, roof_x + roof_w - 1, roof_y], fill=edge)
        d.rectangle([roof_x + 2, roof_y + 2, roof_x + roof_w - 3, roof_y + 2], fill=pane)
    rooftop(d, rng, roof_x, roof_y, roof_w, face, side, edge)
    x0, x1 = (x + 2, x + w - flank - 2) if lit_left else (x + flank + 1, x + w - 3)
    windows(d, rng, x0, top + 3, x1, base - 2, cell, lit, face, pane)
    if w > 12 and rng.random() < 0.22:
        neon = rng.choice(NEONS)
        nx = x + w - flank if lit_left else x + flank - 1
        d.line([nx, top + 2, nx, top + min(h - 3, rng.randint(10, 24))], fill=neon)


def skyline(w, h, base, seed, sun_x, widths, heights, tones, cell, lit):
    """Rangée d'immeubles ; « heights(x) » donne la hauteur moyenne au point x (0 : trouée)."""
    img, d = layer(w, h)
    rng = random.Random(seed)
    x = -6
    while x < w:
        bw = rng.randint(*widths)
        bh = int(heights(x + bw / 2) * rng.uniform(0.6, 1.25))
        if bh > 3:
            tower_block(d, rng, x, base, bw, bh, tones, cell, lit, sun_x)
        x += bw + rng.choice((-2, -1, 0, 0, 1, 3))
    return img


def neon_sign(img, x, y, word, color, legs=0, font=FONT_3X5, vertical=False):
    """Caisson d'enseigne, ses lettres et ses pieds ; renvoie le halo à poser ensuite."""
    rows = 7 if font is FONT_5X7 else 5
    wide = [len(font[c]) // 2 for c in word]
    w, h = (max(wide), (rows + 1) * len(word) - 1) if vertical else (sum(wide) + len(word) - 1, rows)
    d = ImageDraw.Draw(img)
    for px in (x + 1, x + w - 2):
        d.line([px, y + h, px, y + h + 1 + legs], fill=NIGHT[2])
    d.rectangle([x - 2, y - 2, x + w + 1, y + h + 1], fill=INK, outline=mix(color, INK, 0.55))
    text(img, x, y, word, color, font, vertical)
    return x + w / 2, y + h / 2, w * 0.8 + 9, h * 0.8 + 9, color


def water(img, shore, x_light, dark, light=GOLD, seed=5):
    """Eau noire : la scène s'y reflète en traits horizontaux de plus en plus larges, avec un chemin de lumière."""
    h, w = img.shape[:2]
    rows = np.arange(shore, h)[:, None]
    depth = rows - shore
    run = 2 + depth / 7.0
    shift = rnd(rows, 0, seed) * 40
    cell = np.floor((np.arange(w)[None] + shift) / run).astype(np.int64)
    a, b, c = (rnd(cell, rows, seed + k) for k in (1, 2, 3))
    sx = (cell + 0.5) * run - shift + (a - 0.5) * (2 + depth * 0.4)
    sy = shore - 1 - depth * 1.05 - (b - 0.35) * (2 + depth * 0.35)
    seen = img[sy.astype(int).clip(0, shore - 1), sx.astype(int).clip(0, w - 1)]
    fall = np.clip(1.05 - depth / 170.0, 0.3, 1)
    img[shore:] = np.maximum(rgb(dark), mirrored(seen, (0.3 + 0.7 * c) * fall))
    path = np.exp(-(((cell + 0.5) * run - shift - x_light) / (9 + depth * 0.62)) ** 2) * np.clip(1.2 - depth / 130.0, 0.2, 1)
    for tone, level in ((light[1], 0.36), (light[2], 0.62), (light[3], 0.84)):
        img[shore:][path * (0.45 + 0.75 * a) > level] = rgb(tone)


# ---------------------------------------------------------------- Rémanence et port

def rift(img, points, width, seed=3):
    """Fissure de Rémanence : cœur de nuit étoilée, bords blancs, franges cyan et magenta."""
    ys, xs = [p[1] for p in points], [p[0] for p in points]
    for y in range(ys[0], ys[-1] + 1):
        near, far = sorted(float(np.interp(y + o, ys, xs)) for o in (-0.5, 0.5))
        half = width * math.sin(math.pi * (y - ys[0] + 1) / (ys[-1] - ys[0] + 2)) ** 1.3
        left, right = round(near - half), round(far + half)
        for x in range(left - 1, right + 2):
            if not 0 <= x < img.shape[1]:
                continue
            if x == left - 1 or x == right + 1:
                img[y, x] += (rgb(CYAN[2] if x < left else MAGENTA[2]) - img[y, x]) * (0.9 if half > 0.6 else 0.6)
            elif x in (left, right) or half < 0.8:
                img[y, x] = rgb(WHITE)
            else:
                star = rnd(x, y, seed)
                img[y, x] = rgb(VIOLET[3] if star < 0.10 else VIOLET[0] if star < 0.35 else INK)


def spark_line(img, points, color):
    """Fêlure d'un pixel entre des points."""
    im, d = layer(img.shape[1], img.shape[0])
    d.line(points, fill=color)
    over(img, im)


def gantry(d, x, base, h, reach, tone, edge, lamp):
    """Portique à conteneurs ; « reach » donne la portée de la flèche et son sens."""
    way = 1 if reach > 0 else -1
    top, deck = base - h, base - int(h * 0.62)
    legs = (x, x + way * h // 4)
    for leg in legs:
        d.line([leg, base, leg, deck], fill=tone, width=2)
    d.line([legs[0], base - 6, legs[1], base - 6], fill=tone)
    d.line([legs[0], base - 6, legs[1], deck], fill=tone)
    d.rectangle(sorted_box(x - way * h // 5, deck - 2, x + reach, deck), fill=tone)
    d.line([x - way * h // 5, deck - 2, x + reach, deck - 2], fill=edge)
    mast = x + way * h // 9
    d.line([legs[0], deck, mast, top, legs[1], deck], fill=tone)
    d.line([x - way * h // 5, deck - 2, mast, top, x + int(reach * 0.55), deck - 2], fill=tone)
    d.line([mast, top, x + reach - way * 2, deck - 2], fill=tone)
    trolley = x + int(reach * 0.6)
    d.rectangle(sorted_box(trolley, deck, trolley + way * 4, deck + 2), fill=tone)
    d.line([trolley + way * 2, deck, trolley + way * 2, deck + h // 5], fill=tone)
    for px, py in ((mast, top - 1), (x + reach, deck - 3)):
        d.point([px, py], fill=lamp)


def sorted_box(x0, y0, x1, y1):
    return [min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)]


CARGO = [RUST[1], RUST[2], NIGHT[3], STEEL[0], STEEL[1], mix(CYAN[0], CYAN[1], 0.4), mix(MAGENTA[0], NIGHT[2], 0.4), GREEN[0]]


def cargo_ship(d, x, base, length, tone, edge, shade, seed):
    """Porte-conteneurs à quai : coque, piles de couleurs, château éclairé."""
    rng = random.Random(seed)
    deck = base - 9
    d.polygon([(x, deck), (x + length, deck), (x + length - 6, base), (x + 5, base)], fill=tone)
    d.line([x, deck, x + length, deck], fill=edge)
    for cx in range(x + 24, x + length - 12, 9):
        for level in range(rng.randint(2, 4)):
            col = mix(rng.choice(CARGO), tone, shade)
            top = deck - 4 * (level + 1)
            d.rectangle([cx, top, cx + 7, top + 3], fill=col)
            d.line([cx, top, cx + 7, top], fill=mix(col, WHITE, 0.14))
    d.rectangle([x + 8, deck - 24, x + 19, deck], fill=tone)
    d.rectangle([x + 6, deck - 26, x + 21, deck - 24], fill=tone)
    d.line([x + 6, deck - 26, x + 21, deck - 26], fill=edge)
    for wy in range(deck - 22, deck - 3, 4):
        for wx in range(x + 10, x + 18, 3):
            d.line([wx, wy, wx + 1, wy], fill=GOLD[3] if rng.random() < 0.7 else tone)
    d.line([x + 13, deck - 34, x + 13, deck - 26], fill=tone)


# ---------------------------------------------------------------- Écran titre
SHORE = 318
SUN = (240, 226, 36)
CRACK = [(286, 122), (279, 136), (283, 148), (270, 164), (273, 178), (259, 194), (263, 208), (245, 222), (249, 236),
         (232, 248), (234, 257), (229, 266)]
BRANCHES = [[(262, 203), (274, 208), (279, 205), (290, 211)], [(247, 224), (236, 218), (224, 221), (213, 214)],
            [(240, 243), (250, 250), (256, 248)], [(281, 140), (291, 136), (296, 127)], [(271, 170), (262, 166), (257, 157)]]


def crack_x(y):
    return np.interp(y, [p[1] for p in CRACK], [p[0] for p in CRACK])


def false_sun(img):
    """Le faux soleil de HELIA : disque à lamelles, coupé en deux moitiés qui ont glissé."""
    cx, cy, r = SUN
    x, y = grid(img)
    slipped = x > crack_x(y)
    dx, dy = x - cx - 2 * slipped, y - cy + 3 * slipped
    d = np.hypot(dx, dy) / r
    value = 0.93 - 0.55 * np.clip(d, 0, 1) ** 2.6 - 0.12 * (dy / r) - 0.08 * (dx / r)
    slat = np.zeros(d.shape, bool)
    for k, start in enumerate((7, 14, 20, 25, 29, 32)):
        slat |= (dy > start) & (dy < start + 1 + k * 0.32)
    disc = grade(np.where(slat, value - 0.40, value), [GOLD[1], GOLD[2], mix(GOLD[2], GOLD[3], 0.5), GOLD[3], GOLD[4], WHITE])
    img[d < 1] = disc[d < 1]


def sun_cradle(img):
    """Croissant d'or qui porte le soleil, et l'arc en tirets de son anneau de réglage."""
    cx, cy, r = SUN
    x, y = grid(img)
    out = np.hypot(x - cx, y - cy)
    hold = (out < r + 8.5) & (np.hypot(x - cx, y - cy + 6) > r + 7.2) & (y > cy)
    body = grade(0.75 - (x - cx) / (r * 2.2) - (out - r - 3) / 14, [GOLD[0], GOLD[1], GOLD[2], GOLD[3], GOLD[4]])
    img[hold] = body[hold]
    turn = np.degrees(np.arctan2(cy - y, x - cx))
    arc = (np.abs(out - r - 6) < 0.6) & (turn > 14) & (turn < 166) & (turn % 13 > 3)
    img[arc] = rgb(GOLD[2])


def lighthouse_tower(w, h):
    """La Tour Phare sur son môle : fût évasé, balcons d'or, fente éclairée."""
    img, d = layer(w, h)
    cx, cy, r = SUN
    top = cy + r + 5
    for y in range(top, SHORE + 1):
        t = (y - top) / (SHORE - top)
        half = 4.2 + 2.6 * t + 9 * t ** 5
        dusk = 0.55 * t
        for x in range(round(cx - half), round(cx + half) + 1):
            s = (x - cx) / half
            slit = abs(x - cx) <= 1
            tone = GOLD[4] if s < -0.86 else STEEL[5] if s < -0.45 else STEEL[4] if s < 0.2 else STEEL[2] if s < 0.8 else GOLD[2]
            if slit:
                tone = (GOLD[3] if y % 3 else NIGHT[1])
            put_px(img, x, y, tone if slit else mix(tone, VIOLET[0], dusk))
    for t in (0.0, 0.3, 0.6):
        y = round(top + t * (SHORE - top))
        half = 7 + 3 * t
        d.line([cx - half, y, cx + half, y], fill=GOLD[3])
        d.line([cx - half + 1, y + 1, cx + half - 1, y + 1], fill=GOLD[0])
    d.rectangle([cx - 30, SHORE - 4, cx + 30, SHORE], fill=NIGHT[0])
    d.line([cx - 30, SHORE - 5, cx + 30, SHORE - 5], fill=GOLD[2])
    for x in range(cx - 28, cx + 30, 4):
        d.line([x, SHORE - 3, x, SHORE - 2], fill=GOLD[3])
    return img


def drone(d, x, y, lamp):
    """Drone de livraison au loin : corps, rotors, feu."""
    d.line([x - 4, y - 1, x - 2, y - 1], fill=STEEL[2])
    d.line([x + 2, y - 1, x + 4, y - 1], fill=STEEL[2])
    d.line([x - 3, y, x + 3, y], fill=NIGHT[0])
    d.rectangle([x - 1, y, x + 1, y + 2], fill=NIGHT[0])
    d.point([x, y + 2], fill=lamp)


TITLE_SIGNS = [  # x, y, mot, couleur, hauteur des pieds, vertical
    (112, 296, "BAR", CYAN[2], 4, False), (306, 270, "AUBE+", GOLD[3], 7, False), (160, 268, "HOTEL", MAGENTA[2], 0, True),
    (354, 296, "VITE", ORANGE[2], 5, False), (66, 281, "06:12", RED[2], 5, False),
]


def title_background():
    """Port-Brumaire sous le Voile : ciel, trois plans de ville, le port, la Tour et son soleil fissuré."""
    w = h = 480
    img = veil(w, h, SHORE - 4, SUN, 1.05, 0.9, 8)
    _, y = grid(img)
    haze(img, mix(MAGENTA[0], MAGENTA[1], 0.3), 0.8 * np.clip((y - SHORE + 55) / 55, 0, 1))
    glow(img, SUN[0], SHORE - 6, 150, 70, ORANGE[1], 0.8, 1.6)

    def heights(low, high, gap):
        return lambda bx: low + (high - low) * (0.5 + 0.5 * math.sin(bx * 0.045 + 1.2)) * min(1, abs(bx - SUN[0]) / gap)

    far = mix(VIOLET[0], MAGENTA[0], 0.5)
    over(img, skyline(w, h, SHORE, 21, SUN[0], (8, 17), heights(16, 66, 90),
                      (mix(far, MAGENTA[1], 0.25), far, mix(far, MAGENTA[1], 0.6), mix(far, MAGENTA[1], 0.1)), (1, 1, 2), 0.14))
    haze(img, mix(MAGENTA[0], MAGENTA[1], 0.45), 0.6 * np.clip((y - SHORE + 50) / 50, 0, 1) * (y < SHORE))
    glow(img, SUN[0], SHORE - 8, 120, 55, ORANGE[1], 0.6, 1.8)
    over(img, skyline(w, h, SHORE, 34, SUN[0], (13, 25), heights(14, 54, 110),
                      (NIGHT[2], NIGHT[1], NIGHT[3], NIGHT[1]), (1, 2, 2), 0.2))
    haze(img, VIOLET[0], 0.45 * np.clip((y - SHORE + 34) / 34, 0, 1) * (y < SHORE))
    port, d = layer(w, h)
    port.alpha_composite(skyline(w, h, SHORE, 47, SUN[0], (18, 38), heights(6, 38, 120),
                                 (NIGHT[1], NIGHT[0], NIGHT[2], NIGHT[0]), (2, 2, 2), 0.2))
    gantry(d, 92, SHORE, 74, -64, NIGHT[0], NIGHT[2], RED[2])
    gantry(d, 128, SHORE, 60, -52, NIGHT[0], NIGHT[2], RED[2])
    gantry(d, 372, SHORE, 68, 62, NIGHT[0], NIGHT[2], RED[2])
    cargo_ship(d, 372, SHORE + 2, 108, NIGHT[0], NIGHT[3], 0.35, 8)
    for x_drone, y_drone, lamp in ((118, 222, RED[2]), (146, 236, ORANGE[2]), (392, 212, RED[2])):
        drone(d, x_drone, y_drone, lamp)
    halos = [neon_sign(port, *sign[:5], vertical=sign[5]) for sign in TITLE_SIGNS]
    over(img, port)
    for hx, hy, rx, ry, color in halos:
        glow(img, hx, hy, rx, ry, color, 0.35)
    glow(img, SUN[0], SUN[1], 95, 95, GOLD[2], 0.6, 1.5)
    over(img, lighthouse_tower(w, h))
    sun_cradle(img)
    false_sun(img)
    rift(img, CRACK, 3.2)
    for branch in BRANCHES:
        spark_line(img, branch, WHITE)
    img[SHORE - 1] = rgb(INK)
    water(img, SHORE, SUN[0], mix(INK, NIGHT[0], 0.6))
    return to_image(quantize(img))


# ---------------------------------------------------------------- Titre : premier plan
QUAY = 350  # arête du quai
STAND = 369  # ligne où reposent les roues
HAIR = ramp("#432433 #683937 #8a5140 #b8784f")  # les cheveux de Kael, un demi-ton plus sombres : il est à contre-jour
VITE_LOGO = [
    "##....##..##.########.#######",
    "##....##..##.########.#######",
    "##....##..##....##....##.....",
    ".##..##...##....##....#####..",
    ".##..##...##....##....#####..",
    ".##..##...##....##....##.....",
    "..####....##....##....##.....",
    "..####....##....##....#######",
    "...##.....##....##....#######",
]


def wheel(img, cx, cy, r, turn):
    """Roue vue de profil : pneu, jante, rayons et moyeu."""
    for k in range(8):
        a = turn + k * math.pi / 8
        dx, dy = math.cos(a) * (r - 2), math.sin(a) * (r - 2)
        draw_line_px(img, round(cx - dx), round(cy - dy), round(cx + dx), round(cy + dy), NIGHT[3] if k % 2 else NIGHT[2])
    for y in range(cy - r, cy + r + 1):
        for x in range(cx - r, cx + r + 1):
            d = math.hypot(x - cx, y - cy)
            if r - 1.6 < d <= r + 0.3:
                put_px(img, x, y, NIGHT[2] if y < cy - r * 0.4 else NIGHT[1])
            elif r - 2.7 < d <= r - 1.6:
                put_px(img, x, y, STEEL[4] if y < cy - r * 0.3 else STEEL[2] if y < cy + r * 0.4 else STEEL[1])
    fill_ellipse(img, cx + 0.5, cy + 0.5, 2, 2, STEEL[3])


def tube(img, a, b, tone=STEEL[1], shine=STEEL[3]):
    """Tube du cadre, éclairé par le dessus."""
    draw_line_px(img, *a, *b, tone, 2)
    draw_line_px(img, a[0], a[1] - 1, b[0], b[1] - 1, shine)


def cargo_bike():
    """Vélo cargo de profil, sur béquille : roues, cadre long, guidon, selle et feu arrière."""
    img, _ = layer(480, 480)
    wheel(img, 286, 355, 14, 0.2)
    wheel(img, 184, 359, 10, 0.5)
    for a, b in (((286, 355), (266, 359)), ((286, 355), (271, 341)), ((266, 359), (272, 337)), ((266, 359), (251, 335)),
                 ((271, 341), (252, 332)), ((266, 360), (240, 358)), ((240, 358), (196, 358)), ((196, 358), (184, 359)),
                 ((184, 359), (192, 345))):
        tube(img, a, b)
    tube(img, (247, 317), (256, 358))
    draw_line_px(img, 247, 358, 241, STAND, STEEL[1])  # béquille
    draw_line_px(img, 242, STAND, 236, STAND, STEEL[1])
    fill_ellipse(img, 266.5, 359.5, 4, 4, NIGHT[1])  # plateau et manivelles
    fill_ellipse(img, 266.5, 359.5, 2.4, 2.4, STEEL[2])
    draw_line_px(img, 266, 359, 271, 365, STEEL[3])
    fill_rect(img, 269, 366, 6, 2, NIGHT[1])
    draw_line_px(img, 273, 336, 273, 340, STEEL[2])
    poly(img, [(263, 335), (266, 332), (279, 331), (281, 334), (272, 337)], NIGHT[1])  # selle
    draw_line_px(img, 266, 332, 279, 331, NIGHT[3])
    draw_line_px(img, 246, 316, 256, 313, STEEL[2], 2)  # guidon
    draw_line_px(img, 255, 313, 261, 314, NIGHT[1], 2)
    ring, _ = layer(480, 480)
    ImageDraw.Draw(ring).arc([269, 338, 303, 372], 196, 318, fill=STEEL[2])  # garde-boue
    img.alpha_composite(ring)
    fill_rect(img, 301, 350, 3, 3, RED[2])
    put_px(img, 301, 350, RED[3])
    return img


def cargo_box():
    """Caisse VITE : couvercle, face orange usée, bande réfléchissante et logo penché."""
    img, _ = layer(480, 480)
    face = [(196, 332), (243, 332), (240, 356), (199, 356)]
    poly(img, face, ORANGE[1])
    poly(img, [(235, 332), (243, 332), (240, 356), (234, 356)], mix(ORANGE[0], ORANGE[1], 0.35))
    poly(img, [(198, 347), (241, 347), (240, 356), (199, 356)], mix(ORANGE[0], ORANGE[1], 0.35))
    poly(img, [(196, 332), (199, 332), (202, 356), (199, 356)], ORANGE[2])
    poly(img, [(198, 328), (241, 328), (244, 332), (195, 332)], mix(ORANGE[1], ORANGE[2], 0.5))
    draw_line_px(img, 198, 328, 241, 328, ORANGE[3])
    draw_line_px(img, 195, 332, 244, 332, ORANGE[2])
    draw_line_px(img, 196, 333, 243, 333, ORANGE[0])
    fill_rect(img, 200, 350, 40, 3, NIGHT[0])
    for x in range(201, 239, 6):
        fill_rect(img, x, 351, 4, 1, CYAN[3])
    for row, bits in enumerate(VITE_LOGO):  # italique : chaque rangée glisse vers la droite en montant
        for col, bit in enumerate(bits):
            if bit == "#":
                put_px(img, 202 + col + (8 - row) // 2, 338 + row, GOLD[4] if row < 7 else GOLD[3])
    for x, y in ((198, 336), (241, 336)):
        put_px(img, x, y, NIGHT[1])
    draw_line_px(img, 226, 335, 231, 336, ORANGE[0])  # rayures
    draw_line_px(img, 202, 348, 207, 349, ORANGE[0])
    return img


def scarf(img, x0, y0, length, phase, tones, width, lift=0.16):
    """Pan d'écharpe au vent : ruban ondulé à plis éclairés, coupé en biseau."""
    for i in range(length):
        s = i / length
        y = y0 - lift * i + math.sin(i * 0.135 + phase) * (0.8 + 5.5 * s)
        slope = math.cos(i * 0.135 + phase)
        half = width * (0.8 + 0.3 * math.sin(i * 0.10 + phase * 2)) * (1.05 - 0.2 * s)
        top, low = round(y - half), round(y + half)
        for yy in range(top, low + 1 - max(0, i - length + low - top)):
            k = (yy - top) / max(1, low - top)
            tone = tones[2] if k < 0.36 - 0.26 * slope else tones[1] if k < 0.8 - 0.3 * slope else tones[0]
            put_px(img, x0 + i, yy, tone)


def kael_from_behind():
    """Kael assis sur la caisse, de dos : veste indigo à bandes cyan, écharpe d'Inès, cheveux au vent."""
    img, _ = layer(480, 480)
    scarf(img, 231, 302, 62, 0.2, [mix(CORAL[0], INK, 0.45), mix(CORAL[0], INK, 0.15), CORAL[0]], 2.2, 0.20)
    jacket, fold, lit = NIGHT[2], NIGHT[1], NIGHT[3]
    poly(img, [(234, 303), (239, 305), (243, 312), (244, 320), (243, 330), (239, 330), (240, 320), (238, 313), (234, 310)], fold)  # bras d'appui
    draw_line_px(img, 239, 305, 243, 312, jacket)
    fill_rect(img, 239, 329, 5, 2, SKIN_LIGHT[0])
    poly(img, [(216, 328), (236, 328), (237, 331), (215, 331)], NIGHT[0])  # pantalon
    poly(img, [(217, 303), (222, 300), (231, 300), (236, 303), (236, 312), (234, 321), (236, 328), (215, 328), (218, 321), (217, 312)], jacket)
    poly(img, [(231, 302), (236, 303), (236, 312), (234, 321), (236, 328), (230, 328), (230, 320), (232, 311)], fold)
    poly(img, [(217, 304), (221, 302), (220, 311), (221, 321), (219, 328), (215, 328), (218, 321), (217, 312)], lit)
    for a, b in (((222, 316), (226, 322)), ((231, 314), (228, 321)), ((226, 308), (226, 312)), ((220, 326), (227, 324))):
        draw_line_px(img, *a, *b, fold)
    poly(img, [(219, 303), (212, 306), (207, 313), (205, 319), (209, 321), (212, 316), (217, 312)], jacket)  # bras sur le colis
    poly(img, [(214, 305), (208, 312), (205, 318), (207, 319), (211, 313), (217, 307)], lit)
    draw_line_px(img, 212, 316, 218, 311, fold)
    fill_rect(img, 204, 318, 5, 2, SKIN_LIGHT[1])
    poly(img, [(219, 304), (234, 304), (232, 309), (221, 309)], lit)  # capuche rabattue
    draw_line_px(img, 221, 309, 232, 309, fold)
    for x, y, w in ((217, 314, 19), (219, 310, 2), (232, 310, 2)):  # bandes réfléchissantes
        fill_rect(img, x, y, w, 2 if w > 2 else 4, CYAN[1])
        fill_rect(img, x, y, max(1, w * 3 // 5), 1 if w > 2 else 4, CYAN[3])
    draw_line_px(img, 207, 312, 211, 315, CYAN[3])
    draw_line_px(img, 240, 315, 244, 314, CYAN[1], 1)
    # cheveux en bataille, poussés par le vent
    poly(img, [(219, 300), (218, 294), (218, 289), (221, 285), (225, 283), (223, 280), (229, 282), (232, 279), (232, 282),
               (238, 281), (236, 285), (242, 286), (236, 289), (240, 293), (235, 293), (236, 298), (231, 301), (222, 301)], HAIR[1])
    poly(img, [(219, 294), (219, 289), (222, 286), (227, 284), (225, 289), (222, 292), (222, 297)], HAIR[2])
    poly(img, [(231, 290), (235, 291), (234, 299), (228, 301), (222, 301), (226, 297)], HAIR[0])
    for a, b in (((224, 287), (221, 292)), ((229, 285), (226, 290)), ((234, 285), (230, 290))):
        draw_line_px(img, *a, *b, HAIR[3])
    # écharpe enroulée, puis le pan de devant
    fill_ellipse(img, 226.5, 302.5, 9.5, 3.6, CORAL[1])
    fill_ellipse(img, 226, 301.6, 8, 1.8, CORAL[2])
    draw_line_px(img, 219, 305, 233, 305, CORAL[0])
    scarf(img, 232, 304, 47, 2.3, CORAL, 2.6, 0.04)
    return img


def parcel_light(img, x, y):
    """La Rémanence qui fuit du colis : halo, rais frangés et poussière d'or, seulement sur le vide."""
    glow_on_empty(img, x, y, 30, 26, CYAN[2], 92)
    beams, d = layer(480, 480)
    for angle, reach, tone in ((-158, 20, CYAN[2]), (-141, 30, CYAN[3]), (-122, 38, WHITE), (-104, 42, WHITE), (-88, 32, MAGENTA[3]), (-70, 22, MAGENTA[2])):
        for k in range(3, reach):
            px, py = x - 2 + math.cos(math.radians(angle)) * k, y - 1 + math.sin(math.radians(angle)) * k
            d.line([px - k * 0.06, py, px + k * 0.06 + 1, py], fill=(*tone[:3], round(215 * (1 - k / reach) ** 1.3)))
    beams.paste(CLEAR, (0, 0), img.getchannel("A").point(lambda a: 255 if a > 200 else 0))
    img.alpha_composite(beams)
    for k in range(9):
        dx, dy = round((rnd(k, 1, 7) - 0.5) * 34), round(6 + rnd(k, 2, 7) * 30)
        put_px(img, x + dx, y - dy, GOLD[4] if k % 3 else GOLD[2])


def glowing_parcel():
    """Le colis : carton ordinaire dont le rabat laisse fuir de la Rémanence."""
    img, _ = layer(480, 480)
    fill_rect(img, 199, 320, 13, 9, GOLD[1])
    fill_rect(img, 199, 324, 13, 5, mix(GOLD[0], GOLD[1], 0.6))
    fill_rect(img, 209, 320, 3, 9, GOLD[0])
    fill_rect(img, 199, 320, 13, 1, GOLD[3])
    fill_rect(img, 199, 322, 13, 2, WHITE)
    fill_rect(img, 199, 322, 3, 2, CYAN[3])
    fill_rect(img, 209, 322, 3, 2, MAGENTA[3])
    fill_rect(img, 204, 324, 3, 5, GOLD[2])
    return img


def rim_light(img, color, amount):
    """Contre-jour du faux soleil : liseré sur les arêtes tournées vers le ciel (jamais sur les flancs)."""
    px = img.copy().load()

    def crest(x, y):
        return px[x, y][3] > 200 and px[x, y - 1][3] < 40

    for y in range(1, img.height):
        for x in range(1, img.width - 1):
            if crest(x, y) and (crest(x - 1, y) or crest(x + 1, y)):
                img.putpixel((x, y), mix(px[x, y], color, amount))


def container_stack():
    """Conteneurs sombres au bord gauche, liserés par le contre-jour."""
    img, d = layer(480, 480)
    for y0, y1, x1, tone in ((330, 378, 62, mix(CYAN[0], INK, 0.55)), (290, 330, 50, mix(RUST[0], INK, 0.35))):
        d.rectangle([-1, y0, x1, y1], fill=tone)
        for x in range(1, x1 - 6, 5):
            d.line([x, y0 + 4, x, y1 - 4], fill=mix(tone, INK, 0.5))
            d.line([x + 1, y0 + 4, x + 1, y1 - 4], fill=mix(tone, STEEL[2], 0.22))
        d.rectangle([x1 - 5, y0, x1, y1], fill=mix(tone, INK, 0.45))
        d.line([x1, y0, x1, y1], fill=mix(tone, GOLD[2], 0.55))
        d.line([0, y0, x1, y0], fill=mix(tone, GOLD[2], 0.4))
        d.line([0, y1 - 2, x1, y1 - 2], fill=mix(tone, INK, 0.6))
    text(img, 12, 299, "HELIA", mix(GOLD[1], RUST[0], 0.35))
    text(img, 12, 341, "PB-612", mix(STEEL[2], CYAN[0], 0.4))
    fill_rect(img, 54, 337, 2, 2, RED[2])
    return img


def street_lamp():
    """Lampadaire HELIA au bord droit."""
    img, d = layer(480, 480)
    d.polygon([(447, 376), (449, 256), (452, 256), (455, 376)], fill=NIGHT[2])
    d.line([448, 372, 449, 256], fill=STEEL[2])
    d.rectangle([444, 370, 458, 377], fill=NIGHT[1])
    d.line([444, 370, 458, 370], fill=STEEL[2])
    d.line([451, 256, 446, 246, 434, 242, 420, 242], fill=NIGHT[2], width=2)
    d.line([450, 254, 445, 245, 434, 241, 420, 241], fill=STEEL[2])
    d.rectangle([410, 241, 428, 243], fill=NIGHT[2])
    d.rectangle([411, 244, 427, 245], fill=GOLD[4])
    d.line([411, 246, 427, 246], fill=GOLD[3])
    d.rectangle([446, 318, 457, 334], fill=NIGHT[0], outline=GOLD[1])  # affichette AUBE+
    d.rectangle([449, 325, 454, 327], fill=GOLD[2])
    d.line([448, 329, 455, 329], fill=GOLD[1])
    return img


def lamp_cone():
    """Lumière du lampadaire : or sous l'ampoule, rose plus bas, et la bruine qu'elle attrape."""
    img, d = layer(480, 480)
    for row in range(247, 372):
        t = (row - 247) / 125
        tone = mix(GOLD[3], MAGENTA[2], min(1, t * 1.8))
        for spread, alpha in ((8 + 42 * t, 34), (6 + 27 * t, 62)):
            d.line([419 - spread, row, 419 + spread, row], fill=(*tone[:3], round(alpha * (1 - t) ** 1.2)))
    for k in range(46):
        t = rnd(k, 0, 3) * 0.85
        x, y = round(419 + (rnd(k, 1, 3) - 0.5) * 2 * (7 + 38 * t)), round(248 + 122 * t)
        d.line([x, y, x - 1, y + 3], fill=(*GOLD[4][:3], round(150 * (1 - t))))
    return img


def bollard(x):
    """Bitte d'amarrage et sa boucle de cordage."""
    img, d = layer(480, 480)
    d.rectangle([x - 4, 348, x + 4, 360], fill=NIGHT[2])
    d.rectangle([x - 4, 348, x - 2, 360], fill=STEEL[1])
    d.ellipse([x - 6, 343, x + 6, 350], fill=NIGHT[3])
    d.line([x - 4, 344, x + 4, 344], fill=mix(GOLD[2], NIGHT[3], 0.3))
    for k in (353, 355, 357):
        d.line([x - 5, k, x + 5, k + 1], fill=mix(SKIN_LIGHT[0], NIGHT[1], 0.45))
    return img


def wet_quay(bg, props):
    """Quai mouillé en perspective : dalles, ligne jaune, flaques qui renvoient le ciel et les objets."""
    h = w = 480
    out = np.zeros((h, w, 3), np.float32)
    x, y = grid(out)
    horizon = SHORE
    depth = 508.0 / np.maximum(y - horizon, 1)
    side = (x - 240) * depth / 420
    base = grade(0.35 + 0.35 * noise(side * 2.2, depth * 1.3, 61, 4) + 0.18 * np.exp(-((x - 236) / 90) ** 2), [INK, NIGHT[0], CONCRETE[0], CONCRETE[1]])
    joint = (np.abs(side / 2.2 - np.round(side / 2.2)) * 2.2 * 420 / depth < 0.55) | (np.abs(depth / 2 - np.round(depth / 2)) * 2 < depth * depth / 1100)
    base[joint] = rgb(INK)
    wet = noise(side * 0.75 + 4.2, depth * 0.62, 77, 4)
    pool = wet > 0.53
    ripple = np.round(np.sin(y * 1.9 + noise(x / 9, y / 2, 5, 2) * 9) * (0.6 + (y - QUAY) / 60)).astype(int)
    xi = (np.arange(w)[None] + ripple).clip(0, w - 1)
    rows = np.arange(h)[:, None]
    sky = bg[(2 * horizon - rows).clip(0, horizon - 1), xi]
    out[:] = np.maximum(base, base * 0.5 + mirrored(sky, np.where(pool, 0.82, 0.22)))
    rim = pool & ~np.roll(pool, 1, 0)
    out[rim] = out[rim] * 0.6 + rgb(STEEL[2]) * 0.4
    mirror = np.asarray(props, np.float32)[(2 * STAND - rows).clip(0, h - 1), xi] / 255
    alpha = mirror[..., 3:] * np.where(pool, 0.72, 0.38)[..., None] * (np.arange(h) > STAND)[:, None, None]
    out[:] = out * (1 - alpha) + mirror[..., :3] * alpha * 0.8
    line = (np.abs(depth - 13.0) < 0.42) & (noise(x / 5, y / 2, 9, 2) > 0.36)
    out[line] = rgb(GOLD[2]) * 0.55 + out[line] * 0.45
    curb = (y >= QUAY) & (y < QUAY + 4)
    out[curb] = grade(0.5 + 0.35 * noise(x / 4, y / 1.5, 15, 2), [CONCRETE[1], CONCRETE[2], CONCRETE[3]])[curb]
    out[curb & (np.abs(side / 2.2 - np.round(side / 2.2)) < 0.03)] = rgb(CONCRETE[0])
    out[QUAY] = rgb(CONCRETE[4]) * (1 - 0.8 * np.exp(-((x[0] - 240) / 110) ** 2))[:, None] + rgb(GOLD[3]) * (0.8 * np.exp(-((x[0] - 240) / 110) ** 2))[:, None]
    out[QUAY + 4] = rgb(INK)
    glow(out, 419, 373, 74, 13, GOLD[2], 0.45, 1.4)
    glow(out, 205 + RIDER_SHIFT, 366, 46, 10, CYAN[2], 0.35, 1.6)
    haze(out, INK, 0.9 * np.clip((y - 392) / 88, 0, 1) ** 1.2)
    return out


RIDER_SHIFT = -10  # sa tête se détache à gauche de la Tour, et le colis reste à droite du menu en paysage


def title_foreground(bg):
    """Premier plan transparent : quai mouillé, Kael sur son vélo cargo, le colis qui luit."""
    bike, box, kael, parcel = cargo_bike(), cargo_box(), kael_from_behind(), glowing_parcel()
    tint_near(kael, 206, 322, 20, CYAN[3], 0.55)
    tint_near(box, 205, 330, 15, CYAN[4], 0.6)
    rim_light(bike, GOLD[3], 0.5)
    rim_light(kael, GOLD[3], 0.6)
    rider, _ = layer(480, 480)
    for part in (bike, box, kael, parcel):
        rider.alpha_composite(add_outline(part, INK))
    props, _ = layer(480, 480)
    for part in (container_stack(), street_lamp(), bollard(96), bollard(352)):
        props.alpha_composite(add_outline(part, INK))
    props.alpha_composite(rider, (0, 0), (-RIDER_SHIFT, 0))
    floor = wet_quay(np.asarray(bg.convert("RGB"), np.float32) / 255, props)
    floor = np.dstack([quantize(floor), np.ones((480, 480))])
    floor[:QUAY] = 0
    img = Image.fromarray((floor * 255 + 0.5).astype(np.uint8), "RGBA")
    img.alpha_composite(props)
    parcel_light(img, 205 + RIDER_SHIFT, 322)
    img.alpha_composite(lamp_cone())
    return img


# ---------------------------------------------------------------- Fonds de combat : perspective
BW, BH = 480, 270


class Stage:
    """Scène à un point de fuite, en mètres : x vers la droite, h en hauteur, z en profondeur."""

    def __init__(self, view, flip=1):
        self.vx, self.vy, self.eye, self.focal, self.fog, self.near, self.reach = view
        self.flip = flip  # -1 : la même scène à l'envers sous le sol, c'est-à-dire son reflet
        self.img, self.d = layer(BW, BH)
        self.lights = []

    def at(self, x, h, z):
        s = self.focal / z
        return self.vx + x * s, self.vy + (self.eye - self.flip * h) * s

    def tone(self, color, z):
        """La brume mange les couleurs avec la distance."""
        return mix(color, self.fog, 1 - math.exp(-max(0.0, z - self.near) / self.reach))

    def shape(self, points, color):
        flat = [tuple(round(c) for c in self.at(*p)) for p in points]
        self.d.polygon(flat, fill=self.tone(color, sum(p[2] for p in points) / len(points)))

    def side(self, x, z0, z1, h0, h1, color):
        """Pan de mur latéral."""
        self.shape([(x, h0, z0), (x, h1, z0), (x, h1, z1), (x, h0, z1)], color)

    def front(self, x0, x1, h0, h1, z, color):
        """Plan qui nous fait face."""
        self.shape([(x0, h0, z), (x0, h1, z), (x1, h1, z), (x1, h0, z)], color)

    def flat(self, x0, x1, z0, z1, h, color):
        """Plan horizontal."""
        self.shape([(x0, h, z0), (x1, h, z0), (x1, h, z1), (x0, h, z1)], color)

    def line(self, a, b, color, width=1):
        ends = [tuple(round(c) for c in self.at(*p)) for p in (a, b)]
        self.d.line(ends, fill=self.tone(color, (a[2] + b[2]) / 2), width=width)

    def light(self, x, h, z, rx, ry, color, strength):
        """Halo (rayons en mètres) posé après le dessin."""
        cx, cy = self.at(x, h, z)
        self.lights.append((cx, cy, rx * self.focal / z, ry * self.focal / z, color, strength))

    def shine(self, img):
        for cx, cy, rx, ry, color, strength in self.lights:
            glow(img, cx, cy, rx, ry, spill(color), strength, 1.7)


def ground(view):
    """Coordonnées du sol (x, z en mètres) sous chaque pixel ; z infini au-dessus de l'horizon."""
    vx, vy, eye, focal = view[:4]
    x, y = grid(np.zeros((BH, BW)))
    z = eye * focal / np.maximum(y - vy, 0.35)
    return (x - vx) * z / focal, z


def smear(img, reach):
    """Étire un reflet à la verticale et adoucit ses bords, comme sur un bitume mouillé."""
    rows, columns = np.arange(BH), np.arange(BW)
    offsets = [(k, side) for k in range(-reach, reach + 1, 3) for side in (-2, 0, 2)]
    return sum(img[(rows + k).clip(0, BH - 1)][:, (columns + side).clip(0, BW - 1)] for k, side in offsets) / len(offsets)


def compose(view, sky, scene, base, gloss, pool, ripple=1.0, stretch=12, start=None, grime=0.0):
    """Assemble un fond : lointain, sol qui renvoie la scène (bitume lustré, flaques nettes), puis la scène."""
    # « start » : première ligne ou masque du sol, quand le lointain (eau, vide) descend sous l'horizon ;
    # « grime » : force des coulures sur les parois.
    vy = view[1]
    up, down = Stage(view), Stage(view, -1)
    scene(up)
    scene(down)
    rows = np.arange(BH)
    past = rows - 2 * vy  # au-delà du haut du ciel, le reflet va et vient sur ses vingt premières rangées
    below = sky[np.where(past > 0, 20 - np.abs(20 - past % 40), -past)]
    over(below, down.img)
    down.shine(below)
    x, y = grid(below)
    shift = np.round(np.sin(y * 0.9 + noise(x / 14, y / 4, 5, 2) * 8) * ripple * np.clip((y - vy) / 60, 0, 1.6)).astype(int)
    below = below[rows[:, None], (np.arange(BW)[None] + shift).clip(0, BW - 1)]
    img = sky.copy()
    soil = np.maximum(base, base * 0.45 + mirrored(smear(below, stretch), gloss))
    soil = np.where(pool[..., None], base * 0.3 + mirrored(below, np.full((BH, BW), 0.85)), soil)
    floor = start if isinstance(start, np.ndarray) else y > (start or vy)
    img[floor] = soil[floor]
    over(img, up.img)
    walls = (np.asarray(up.img)[..., 3] > 0) & (img.max(-1) < 0.62)
    img *= 1 - (walls * grime * noise(x / 2.3, y / 15, 71, 3))[..., None]
    up.shine(img)
    return img


def finish(img, accent=None):
    """Bas de l'image fondu vers l'encre (le moteur prolonge le décor en portrait), puis palette."""
    _, y = grid(img)
    haze(img, INK, np.clip((y - 196) / 58, 0, 1) ** 1.5)
    img[262:] = rgb(INK)
    return to_image(quantize(img, accent=accent))


def distant_tower(img, cx, base, r, height):
    """La Tour Phare au loin : fût, croissant, soleil fêlé et son halo."""
    cy = base - height
    x, y = grid(img)
    halo = np.zeros_like(img)
    for reach, tone, strength in ((10, MAGENTA[1], 0.6), (5.5, ORANGE[1], 0.6), (3, GOLD[2], 0.8)):  # du violet à l'or
        glow(halo, cx, cy, r * reach, r * reach * 0.85, tone, strength, 1.7)
    clouds = 0.55 + 0.9 * noise((x + y * 0.4) / 24, y / 5, 47, 3)  # les nuages accrochent la lueur
    img[:] = 1 - (1 - img) * (1 - np.clip(halo * clouds[..., None], 0, 1))
    drop = np.clip((y - cy - r) / (height - r), 0, 1)
    half = r * (0.12 + 0.08 * drop + 0.30 * drop ** 5)
    shaft = (np.abs(x - cx) < half) & (y > cy + r) & (y < base)
    img[shaft] = grade(0.72 - 0.5 * drop - 0.25 * (x > cx), [NIGHT[1], NIGHT[3], STEEL[2], STEEL[4], GOLD[4]])[shaft]
    d = np.hypot(x - cx, y - cy)
    hold = (d < r * 1.28) & (np.hypot(x - cx, y - cy + r * 0.18) > r * 1.2) & (y > cy)
    img[hold] = grade(0.6 - (x - cx) / (r * 2.6), [GOLD[0], GOLD[1], GOLD[2], GOLD[3]])[hold]
    disc = d < r
    img[disc] = grade(0.95 - 0.5 * (d / r) ** 2.4 - 0.2 * (y - cy) / r, [GOLD[1], GOLD[2], GOLD[3], GOLD[4], WHITE])[disc]
    spark_line(img, [(cx + r * 0.45, cy - r * 1.3), (cx + r * 0.1, cy - r * 0.4), (cx + r * 0.3, cy), (cx - r * 0.3, cy + r)], INK)


def sign_at(stage, x, h, z, word, color, font=FONT_5X7, vertical=False, strength=0.5):
    """Enseigne néon en drapeau : toujours de face, lisible, retournée dans le reflet."""
    box = Image.new("RGBA", (120, 120), CLEAR)
    neon_sign(box, 40, 20, word, color, 0, font, vertical)
    box = box.crop(box.getbbox())
    cx, cy = stage.at(x, h, z)
    if stage.flip < 0:
        box = box.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    left, top = round(cx - box.width / 2), round(cy - box.height / 2)
    stage.img.alpha_composite(box, (max(0, left), max(0, top)), (max(0, -left), max(0, -top)))
    scale = stage.focal / z
    stage.light(x, h, z, (box.width * 0.8 + 16) / scale, (box.height * 0.8 + 16) / scale, color, strength)


def wall_text(stage, x, z, h, word, size, color, font=FONT_5X7):
    """Lettres peintes en perspective sur un mur latéral ; « z » : première lettre lue, « size » : taille d'un point."""
    step = -1 if x > 0 else 1
    column = 0
    for char in word:
        for bits in bytes.fromhex(font[char]):
            for row in range(7):
                if bits >> row & 1:
                    za, top = z + step * column * size, h - row * size
                    stage.side(x, za, za + step * size, top - size, top, color)
            column += 1
        column += 1


def room(stage, half, height, end):
    """Lance un rayon par pixel jusqu'aux parois d'une salle : position (x, h, z), masques côtés, plafond, au-dessus du sol."""
    px, py = grid(np.zeros((BH, BW)))
    kx, ky = (px - stage.vx) / stage.focal, stage.flip * (stage.vy - py) / stage.focal
    h0 = stage.flip * stage.eye
    to_side = half / np.maximum(np.abs(kx), 1e-6)
    to_top = np.where(ky > 1e-6, (height - h0) / np.where(ky > 1e-6, ky, 1), 1e9)
    z = np.minimum(np.minimum(to_side, to_top), end)
    h = h0 + ky * z
    top = (to_top < to_side) & (to_top < end)
    return kx * z, h, z, (to_side < to_top) & (to_side < end), top, h > 0


def paint_room(stage, tone, z, shown):
    """Pose des parois calculées dans la scène, avec la brume de distance."""
    fog = np.clip(1 - np.exp(-np.maximum(z - stage.near, 0) / stage.reach), 0, 1)
    tone = tone + (rgb(stage.fog) - tone) * fog[..., None]
    stage.img.alpha_composite(Image.fromarray((np.dstack([np.clip(tone, 0, 1), shown]) * 255 + 0.5).astype(np.uint8), "RGBA"))


def lamps_at(lamps, x, h, z, soft):
    """Lumière reçue d'une liste de lampes (x, h, z, force)."""
    return sum(k / (1 + ((x - lx) ** 2 + (h - lh) ** 2 + (z - lz) ** 2) / soft) for lx, lh, lz, k in lamps)


def grid_lines(u, size, foot):
    """Vrai sur les joints d'un quadrillage de pas « size », jamais plus fins qu'un pixel."""
    return (u / size) % 1 * size < foot


# ---------------------------------------------------------------- Fond : les Néons
NEON_FOG = mix(VIOLET[0], MAGENTA[1], 0.35)
# côté, z proche, z lointain, retrait x, hauteur, teinte, rampe de la vitrine
STREET = [
    (-1, 62, 95, 7.8, 21, NIGHT[1], None), (1, 60, 95, 8.4, 26, NIGHT[1], None),
    (-1, 42, 62, 9.8, 34, NIGHT[2], CYAN), (1, 44, 60, 7.6, 17, NIGHT[1], MAGENTA),
    (-1, 29, 42, 8.0, 15, NIGHT[1], GOLD), (1, 30, 44, 9.9, 26, NIGHT[2], ORANGE),
    (-1, 19, 29, 9.9, 24, NIGHT[2], MAGENTA), (1, 21, 30, 8.2, 13, NIGHT[1], CYAN),
    (-1, 12.5, 19, 8.6, 14, NIGHT[1], GOLD), (1, 13, 21, 10.2, 22, NIGHT[2], ORANGE),
    (-1, 7, 12.5, 10.4, 20, NIGHT[1], None), (1, 7, 13, 9.0, 14, NIGHT[1], None),
]


def shopfront(stage, rng, wall, way, z0, z1, ramp):
    """Vitrine : lumière en dégradé, étagères et marchandises en ombre, store rayé."""
    stage.side(wall, z0, z1, 0.3, 2.5, ramp[1])
    stage.side(wall, z0, z1, 1.0, 2.5, ramp[2])
    stage.side(wall, z0, z1, 1.9, 2.5, ramp[3])
    z = z0 + 0.2
    while z < z1 - 0.5:
        high = rng.uniform(0.25, 0.75)
        base = rng.choice((0.3, 1.15, 1.15))
        stage.side(wall, z, z + 0.32, base, base + high, ramp[0])
        z += rng.uniform(0.4, 0.8)
    stage.side(wall, z0, z1, 1.05, 1.15, ramp[0])
    z = z0
    while z < z1 + 0.1:
        stage.line((wall, 0.2, z), (wall, 2.6, z), INK)
        z += 1.6
    z, k = z0 - 0.2, 0
    while z < z1:
        stage.shape([(wall, 3.3, z), (wall - way * 1.0, 2.6, z), (wall - way * 1.0, 2.6, z + 0.8), (wall, 3.3, z + 0.8)], ramp[k % 2])
        z, k = z + 0.8, k + 1
    stage.light(wall, 1.5, (z0 + z1) / 2, 4.5, 3.0, ramp[2], 0.5)


def street_block(stage, rng, way, z0, z1, x, height, tone, shop):
    """Immeuble en enfilade : pignon, façade, fenêtres à appui, climatiseurs, descente d'eau, vitrine."""
    wall = way * x
    shade, trim = mix(tone, INK, 0.45), mix(tone, NIGHT[3], 0.7)
    stage.front(wall, way * 16, 0, height, z0, shade)
    stage.side(wall, z0, z1, 0, height, tone)
    warm = rng.choice(WINDOWS)
    for level in range(1, int(height // 3)):
        h = 0.9 + level * 3
        stage.line((wall, h - 0.7, z0), (wall, h - 0.7, z1), shade)
        z = z0 + 0.7
        while z + 1.2 < z1:
            lit = rng.random() < 0.3
            glass = warm if rng.random() < 0.8 else rng.choice(WINDOWS)
            stage.side(wall, z, z + 1.2, h, h + 1.6, glass if lit else shade)
            if lit:
                stage.side(wall, z, z + 1.2, h, h + 0.6, mix(glass, tone, 0.5))
            stage.line((wall, h, z + 0.6), (wall, h + 1.6, z + 0.6), shade if lit else tone)
            stage.line((wall, h, z), (wall, h, z + 1.2), trim)
            if rng.random() < 0.22:
                stage.side(wall - way * 0.5, z + 0.2, z + 1.0, h - 0.75, h - 0.15, trim)
                stage.front(wall, wall - way * 0.5, h - 0.75, h - 0.15, z + 0.2, NIGHT[3])
            z += 2.3
        for k in range(3):
            left = x + 0.6 + k * 1.8
            lit = rng.random() < 0.3 and z0 > 14
            stage.front(way * left, way * (left + 0.9), h, h + 1.4, z0, mix(shade, warm, 0.8) if lit else INK)
    stage.line((wall, 0, z1 - 0.4), (wall, height, z1 - 0.4), shade)
    stage.line((wall, height, z0), (wall, height, z1), trim)
    stage.line((wall, 0, z0), (wall, height, z0), trim)
    if shop:
        shopfront(stage, rng, wall, way, z0 + 0.6, z1 - 0.6, shop)


def walker(stage, x, z, tone):
    """Passant sous un parapluie translucide, au loin."""
    stage.front(x - 0.22, x + 0.22, 0, 1.45, z, INK)
    stage.front(x - 0.14, x + 0.14, 1.45, 1.75, z, INK)
    stage.shape([(x - 0.75, 1.85, z), (x - 0.4, 2.2, z), (x + 0.4, 2.2, z), (x + 0.75, 1.85, z)], tone)
    stage.light(x, 1.9, z, 1.6, 1.2, tone, 0.35)


def street_scene(stage):
    """Rue en canyon : immeubles, enseignes, câbles, lampions et passants."""
    rng = random.Random(12)
    for block in STREET:
        street_block(stage, rng, *block)
    for x, z, tone in ((-3.4, 52, CYAN[3]), (3.9, 44, MAGENTA[3]), (5.2, 40, VIOLET[3])):
        walker(stage, x, z, tone)
    for z, h, sag in ((34, 9.5, 1.4), (24, 8.6, 1.6), (17, 7.6, 1.2)):
        points = [(x / 10, h - sag * (1 - (x / 82) ** 2), z) for x in range(-82, 83, 8)]
        for a, b in zip(points, points[1:]):
            stage.line(a, b, INK)
        for a in points[2:-2:3]:
            stage.line((a[0], a[1] - 0.1, z), (a[0], a[1] - 0.45, z), GOLD[3])
            stage.light(a[0], a[1] - 0.3, z, 1.2, 1.2, GOLD[2], 0.45)
    for sign in ((-7.1, 7.6, 32, "HOTEL", MAGENTA[2], FONT_5X7, True), (7.2, 6.4, 33, "BAR", CYAN[2], FONT_5X7, False),
                 (6.6, 9.6, 26, "24/7", GOLD[3], FONT_5X7, False), (-6.9, 3.9, 38, "TABAC", RED[2], FONT_3X5, False),
                 (8.8, 5.0, 18, "NOUILLES", ORANGE[2], FONT_5X7, False), (5.8, 4.2, 48, "AUBE+", GOLD[3], FONT_3X5, False),
                 (-9.4, 6.4, 14.5, "PIXEL", VIOLET[2], FONT_5X7, True)):
        sign_at(stage, *sign)


def neons_background():
    """Rue des Néons : canyon d'enseignes sous la pluie, la Tour au bout."""
    vy, eye, focal = 104, 2.3, 300
    view = (240, vy, eye, focal, NEON_FOG, 9, 30)
    sky = veil(BW, BH, vy, (240, 74), 0.6, 0.8, 6)
    glow(sky, 240, vy, 170, 60, MAGENTA[1], 0.7, 1.5)
    haze_tone = mix(NEON_FOG, MAGENTA[1], 0.3)
    over(sky, skyline(BW, BH, vy + 4, 5, 240, (5, 10), lambda x: 34 - 26 * math.exp(-((x - 240) / 16) ** 2),
                      (haze_tone, NEON_FOG, mix(haze_tone, MAGENTA[2], 0.3), NEON_FOG), (1, 1, 2), 0.22))
    distant_tower(sky, 240, vy + 5, 11, 60)
    side, z = ground(view)
    grain = noise(side * 3, z * 1.4, 61, 4)
    base = grade(0.30 + 0.30 * grain, [INK, NIGHT[0], NIGHT[1], CONCRETE[0], CONCRETE[1]])
    walk = np.abs(side) > 7.0
    base[walk] = grade(0.42 + 0.34 * grain, [NIGHT[0], NIGHT[1], CONCRETE[0], CONCRETE[1], CONCRETE[2]])[walk]
    base[walk & (np.abs(z / 1.6 - np.round(z / 1.6)) * 1.6 < z * z / 900)] = rgb(NIGHT[0])
    pit = np.hypot(side - 2.6, (z - 8.6) * 1.05)
    base[pit < 0.62] = rgb(NIGHT[0])
    base[(pit < 0.62) & (pit > 0.5) | (pit < 0.42) & (np.floor(side * 9) % 2 == 0)] = rgb(CONCRETE[2])
    pool = (noise(side * 0.42 + 9.3, z * 0.30, 78, 4) > 0.55) & (np.abs(side) < 6.6)
    base[pool & ~np.roll(pool, 1, 0)] = rgb(NIGHT[3])
    img = compose(view, sky, street_scene, base, np.where(walk, 0.30, 0.6), pool, 1.2, grime=0.3)
    led = (np.abs(np.abs(side) - 7.0) < np.maximum(0.05, z / focal * 0.55)) & (z % 2.4 < 1.9) & (z < 60)
    img[vy:][led[vy:]] = rgb(CYAN[2])
    for k in range(18):
        zk = 7 + k * k * 0.22
        for way in (-1, 1):
            glow(img, 240 + way * 7.0 * focal / zk, vy + eye * focal / zk, 300 / zk, 60 / zk, CYAN[1], 0.12, 1.3)
    x, y = grid(img)
    haze(img, NEON_FOG, 0.42 * np.exp(-((y - 112) / 13) ** 2) * (0.5 + noise(x / 60, y / 14, 8, 3)))
    return finish(img)


# ---------------------------------------------------------------- Fond : le Quai
COLD_DUSK = [
    INK, NIGHT[0], NIGHT[1], mix(NIGHT[1], NIGHT[2], 0.5), NIGHT[2], mix(NIGHT[2], VIOLET[1], 0.35), mix(VIOLET[1], MAGENTA[1], 0.6),
    mix(MAGENTA[1], RED[1], 0.6), mix(RED[1], GOLD[1], 0.6), GOLD[1], GOLD[2], GOLD[3],
]
QUAI_FOG = mix(NIGHT[2], VIOLET[0], 0.5)
# côté, x intérieur, z proche, z lointain, étage, teinte, marquage
STACKS = [
    (1, 9.6, 36, 48, 0, CYAN[0], ""), (1, 9.6, 36, 48, 1, RUST[1], ""), (1, 9.6, 36, 48, 2, NIGHT[3], ""),
    (-1, 9.0, 27, 39, 0, RUST[1], ""), (-1, 9.0, 27, 39, 1, GREEN[0], ""), (-1, 9.0, 27, 39, 2, RUST[0], ""),
    (1, 9.4, 21, 33, 0, RUST[0], "HELIA"), (1, 9.4, 21, 33, 1, NIGHT[3], ""),
    (-1, 7.8, 13, 25, 0, mix(CYAN[0], CYAN[1], 0.2), "PB-612"), (-1, 7.8, 13, 25, 1, RUST[1], "HELIA"),
    (-1, 8.1, 13, 25, 2, NIGHT[3], ""), (1, 10.6, 10, 20, 0, GREEN[0], ""), (1, 10.4, 10, 20, 1, CYAN[0], ""),
]


def container(stage, way, x, z0, z1, level, tone, label):
    """Conteneur en enfilade : tôle ondulée, montants, portes et barres de verrouillage."""
    near, far = way * x, way * (x + 2.44)
    h0, h1 = level * 2.6 + 0.05, level * 2.6 + 2.55
    face, dark, light = mix(tone, NIGHT[1], 0.35), mix(tone, INK, 0.6), mix(tone, STEEL[3], 0.25)
    stage.side(near, z0, z1, h0, h1, face)
    z = z0 + 0.4
    while z < z1 - 0.3:
        stage.line((near, h0 + 0.2, z), (near, h1 - 0.2, z), dark)
        stage.line((near, h0 + 0.2, z + 0.16), (near, h1 - 0.2, z + 0.16), light)
        z += 0.62
    stage.front(near, far, h0, h1, z0, mix(face, INK, 0.3))
    stage.line((near, h1, z0), (near, h1, z1), light)
    stage.line((near, h0, z0), (near, h0, z1), dark)
    stage.line((near, h1, z0), (far, h1, z0), light)
    for part in (0.0, 0.5, 1.0):
        px = near + (far - near) * part
        stage.line((px, h0, z0), (px, h1, z0), dark if part else light)
    for part in (0.18, 0.34, 0.66, 0.82):
        px = near + (far - near) * part
        stage.line((px, h0 + 0.15, z0), (px, h1 - 0.15, z0), light)
        stage.line((px, h0 + 1.0, z0), (px + way * 0.16, h0 + 1.0, z0), GOLD[1])
    if label == "HELIA":
        wall_text(stage, near, z1 - 1.6 if way > 0 else z0 + 1.6, h1 - 0.45, label, 0.23, mix(STEEL[4], face, 0.45))
    if label and stage.flip > 0:
        cx, cy = stage.at(near + way * 0.35 if way > 0 else far + 0.35, h1 - 0.45, z0)
        text(stage.img, round(cx), round(cy), label, stage.tone(mix(STEEL[4], tone, 0.35), z0), FONT_3X5)


def quay_scene(stage):
    """Terre-plein : conteneurs, mât de projecteurs, bittes d'amarrage."""
    for stack in STACKS:
        container(stage, *stack)
    x, z = 6.2, 31.5
    stage.front(x - 0.16, x + 0.16, 0, 10.6, z, NIGHT[1])
    stage.line((x - 0.16, 0, z), (x - 0.16, 10.6, z), STEEL[2])
    stage.front(x - 1.5, x + 1.5, 10.4, 11.3, z, NIGHT[0])
    for k in range(4):
        stage.front(x - 1.35 + k * 0.72, x - 0.85 + k * 0.72, 10.5, 11.1, z, WHITE)
    stage.light(x, 10.8, z, 6.0, 4.2, STEEL[4], 0.8)
    for bx in (-6.0, -1.4, 3.4):
        stage.front(bx - 0.32, bx + 0.32, 0, 0.7, 31, NIGHT[1])
        stage.front(bx - 0.45, bx + 0.45, 0.62, 0.95, 31, STEEL[1])
        stage.line((bx - 0.45, 0.95, 31), (bx + 0.45, 0.95, 31), STEEL[3])


def light_cone(img, x, y, spread, foot, color, strength):
    """Faisceau de projecteur dans la bruine."""
    gx, gy = grid(img)
    t = np.clip((gy - y) / (foot - y), 0, 1)
    d = np.abs(gx - x) / (4 + spread * t)
    drizzle = 0.75 + 0.5 * (noise((gx + gy * 0.25) / 1.6, gy / 9, 4, 2) > 0.6)
    screen(img, spill(color), strength * np.clip(1 - d, 0, 1) ** 0.6 * (1 - t) ** 1.1 * (gy > y) * (gy < foot) * drizzle)


def quai_background():
    """Port de nuit : eau noire, Tour au loin, portique, porte-conteneurs et terre-plein mouillé."""
    vy, eye, focal, edge, tower = 102, 2.4, 300, 124, 226
    view = (240, vy, eye, focal, QUAI_FOG, 10, 34)
    far = veil(BW, BH, vy, (tower, 62), 0.62, 0.80, 14, COLD_DUSK)
    glow(far, 300, vy, 260, 46, VIOLET[1], 0.7, 1.3)
    back = mix(NIGHT[2], VIOLET[0], 0.5)
    over(far, skyline(BW, BH, vy + 5, 9, tower, (6, 13), lambda x: 12 + 16 * abs(math.sin(x * 0.021 + 0.4)) * min(1, abs(x - tower) / 60),
                      (back, mix(back, INK, 0.3), mix(back, VIOLET[1], 0.6), mix(back, INK, 0.2)), (1, 1, 1), 0.24))
    distant_tower(far, tower, vy + 5, 9, 62)
    port, d = layer(BW, BH)
    port.alpha_composite(skyline(BW, BH, vy + 6, 31, tower, (10, 22), lambda x: 9 * min(1, abs(x - tower) / 30),
                                 (NIGHT[1], NIGHT[0], NIGHT[2], NIGHT[0]), (1, 1, 1), 0.25))
    gantry(d, 160, vy + 7, 46, 40, NIGHT[0], NIGHT[2], RED[2])
    gantry(d, 296, vy + 7, 40, -34, NIGHT[0], NIGHT[2], RED[2])
    over(far, port)
    water(far, vy + 6, tower, mix(INK, NIGHT[0], 0.6), seed=9)
    near, d = layer(BW, BH)
    gantry(d, 418, edge, 100, -104, INK, NIGHT[2], RED[2])
    over(far, near)
    side, z = ground(view)
    grain = noise(side * 2.4, z * 1.1, 23, 4)
    base = grade(0.34 + 0.36 * grain, [NIGHT[0], CONCRETE[0], mix(CONCRETE[0], CONCRETE[1], 0.5), CONCRETE[1], CONCRETE[2]])
    slab = (np.abs(side / 4 - np.round(side / 4)) * 4 < z / focal * 0.6) | (np.abs(z / 4 - np.round(z / 4)) * 4 < z * z / 1500)
    base[slab] = rgb(INK)
    for rail in (18.0, 16.6):
        base[np.abs(z - rail) < z * z / 1400] = rgb(STEEL[1])
    painted = (np.abs(np.abs(side) - 5.6) < np.maximum(0.13, z / focal * 0.6)) & (noise(side * 5, z * 1.7, 12, 3) > 0.38)
    base[painted] = rgb(GOLD[1])
    hazard = (z > 28.5) & (z < 31.8)
    base[hazard] = np.where((np.floor((side + z * 0.9) / 1.1) % 2 == 0)[..., None], rgb(GOLD[1]), rgb(INK))[hazard]
    base[edge:edge + 1] = rgb(STEEL[2])
    pool = (noise(side * 0.34 + 2.1, z * 0.21, 45, 4) > 0.56) & (z < 28)
    base[pool & ~np.roll(pool, 1, 0)] = rgb(CONCRETE[3])
    img = compose(view, far, quay_scene, base, np.full((BH, BW), 0.42), pool, 0.0, start=edge, grime=0.4)
    light_cone(img, 299, 24, 74, 150, STEEL[4], 0.42)
    glow(img, 299, 142, 130, 22, spill(STEEL[4]), 0.45, 1.5)
    x, y = grid(img)
    haze(img, QUAI_FOG, 0.38 * np.exp(-((y - 116) / 12) ** 2) * (0.4 + noise(x / 70, y / 12, 18, 3)))
    return finish(img)


# ---------------------------------------------------------------- Fond : le Métro
METRO_FOG = mix(CYAN[0], INK, 0.5)
FAIENCE = [INK, CONCRETE[0], mix(CONCRETE[0], CONCRETE[1], 0.5), CONCRETE[1], CONCRETE[2], CONCRETE[3], mix(CONCRETE[4], CYAN[1], 0.15), STEEL[3], STEEL[4]]
TUBES = [(x, 5.6, 8.0 + 4.2 * k) for k in range(6) for x in (-3.7, 3.7)]  # tubes fluorescents
DEAD_TUBES = {3, 8}
END, VAULT_HALF, VAULT_SPRING, VAULT_RISE = 34, 12.6, 1.6, 5.6  # mur du fond et ellipse de la voûte, en mètres


def pick(tones, value):
    return tones[max(0, min(len(tones) - 1, int(value * len(tones))))]


def station_vault(stage):
    """Voûte et piédroits carrelés, lancés rayon par rayon : joints, nervures, plaques tombées, flaques de lumière."""
    px, py = grid(np.zeros((BH, BW)))
    kx, ky = (px - stage.vx) / stage.focal, stage.flip * (stage.vy - py) / stage.focal
    base = stage.flip * stage.eye - VAULT_SPRING
    a = (kx / VAULT_HALF) ** 2 + (ky / VAULT_RISE) ** 2
    b, c = base * ky / VAULT_RISE ** 2, (base / VAULT_RISE) ** 2 - 1
    z = (-b + np.sqrt(np.maximum(b * b - a * c, 0))) / np.maximum(a, 1e-9)
    z = np.where(base + ky * z < 0, VAULT_HALF / np.maximum(np.abs(kx), 1e-6), z)
    x, h = kx * z, stage.flip * stage.eye + ky * z
    along = np.where(h < VAULT_SPRING, h - VAULT_SPRING, np.arctan2(np.maximum(h - VAULT_SPRING, 0) / VAULT_RISE, 1.0001 - np.abs(x) / VAULT_HALF * 0.9999) * 6.4)
    along = np.sign(x) * along
    row = np.floor(along / 0.44).astype(int)
    shift = z / 0.88 + 0.5 * (row % 2)
    col = np.floor(shift).astype(int)
    light = 0.0
    for k, (lx, lh, lz) in enumerate(TUBES):
        if k not in DEAD_TUBES:
            light = light + 1 / (1 + ((x - lx) ** 2 + (h - lh) ** 2 + ((z - lz - 1) * 0.8) ** 2) / 3.2)
    value = 0.20 + 0.46 * light + 0.07 * (rnd(row, col, 3) - 0.5) - 0.20 * (noise(x / 2.4 + 9, z / 3.0, 33, 3) - 0.35)
    foot = z / stage.focal
    joint = ((along / 0.44) % 1 * 0.44 < foot * 0.9) | (shift % 1 * 0.88 < foot * 1.1)
    value = np.where(joint & (z < 21), value - 0.10, value)
    value = np.where(rnd(row, col, 8) < 0.018, 0.10, value)
    rib = (z % 4.2) < 0.34
    value = np.where(rib, value * 0.72, value) + 0.10 * ((z % 4.2 > 0.34) & (z % 4.2 < 0.42 + foot))
    paint_room(stage, grade(value, FAIENCE), z, (z < END) & (h > -1.1))


def far_wall(stage):
    """Mur du fond : deux gueules de tunnel, l'escalier de sortie et sa lumière."""
    arch = [(VAULT_HALF * math.cos(a), VAULT_SPRING + VAULT_RISE * math.sin(a), END) for a in np.linspace(0, math.pi, 41)]
    stage.shape([(VAULT_HALF, -1.1, END), *arch, (-VAULT_HALF, -1.1, END)], CONCRETE[1])
    for h in (0.9, 1.8, 2.7, 3.6, 4.5, 5.4, 6.3):
        reach = VAULT_HALF * math.sqrt(max(0, 1 - (max(0, h - VAULT_SPRING) / VAULT_RISE) ** 2))
        stage.line((-reach, h, END), (reach, h, END), CONCRETE[0])
    for cx in (-9.9, 9.9):
        mouth = [(cx + 2.4 * math.cos(a), 1.3 + 2.5 * math.sin(a), END) for a in np.linspace(0, math.pi, 14)]
        frame = [(cx + (x - cx) * 1.16, 1.3 + (h - 1.3) * 1.16, z) for x, h, z in mouth]
        stage.shape([(cx + 2.8, -1.1, END), *frame, (cx - 2.8, -1.1, END)], CONCRETE[3])
        stage.shape([(cx + 2.4, -1.1, END), *mouth, (cx - 2.4, -1.1, END)], INK)
    stage.front(-2.5, 2.5, 0, 3.7, END, CONCRETE[4])
    stage.front(-2.1, 2.1, 0, 3.3, END, INK)
    for k, tone in enumerate((CONCRETE[2], CONCRETE[3], CONCRETE[4], CYAN[1], CYAN[1], CYAN[2], CYAN[3])):
        half, h = 1.95 - k * 0.14, k * 0.36
        stage.front(-half, half, h, h + 0.3, END, mix(tone, INK, 0.62))
        stage.line((-half, h + 0.3, END), (half, h + 0.3, END), tone)
    stage.front(-1.0, 1.0, 2.6, 3.3, END, CYAN[4])
    for way in (-1, 1):
        stage.line((way * 2.0, 0.9, END), (way * 1.05, 3.2, END), STEEL[4])
    stage.light(0, 2.9, END, 3.6, 2.8, CYAN[2], 0.5)


def metro_train(stage, rng):
    """Rame abandonnée le long du quai : tôle, portes, vitres, quelques néons encore vifs, tags."""
    x, z0, z1 = 8.7, 11.5, 33
    stage.front(x, x + 2.6, -0.4, 3.4, z0, NIGHT[1])
    stage.side(x, z0, z1, -0.4, 3.3, STEEL[1])
    stage.side(x, z0, z1, 2.75, 3.3, STEEL[2])
    stage.side(x, z0, z1, 0.95, 1.2, mix(CYAN[1], STEEL[1], 0.4))
    stage.side(x, z0, z1, -0.4, 0.1, INK)
    z = z0 + 0.5
    while z + 1.6 < z1:
        door = int((z - z0) / 1.9) % 3 == 1
        lit = rng.random() < 0.42
        glass = rng.choice((GOLD[2], GOLD[1], CYAN[2])) if lit else NIGHT[0]
        stage.side(x, z, z + 1.5, 0.15 if door else 1.45, 2.65, STEEL[2] if door else NIGHT[1])
        stage.side(x, z + 0.12, z + 1.38, 1.5, 2.5, glass)
        if lit:
            stage.side(x, z + 0.12, z + 1.38, 1.5, 1.8, mix(glass, NIGHT[0], 0.5))
            stage.light(x, 2.0, z + 0.7, 2.2, 1.8, glass, 0.28)
        if door:
            stage.line((x, 0.1, z + 0.75), (x, 2.65, z + 0.75), NIGHT[1])
        z += 1.9
    for start, word, size, tone in ((17.6, "LOU", 0.21, MAGENTA[2]), (24.8, "VIDE", 0.24, GREEN[2]), (31.4, "NON", 0.26, VIOLET[2])):
        wall_text(stage, x, start - 0.12, 1.86, word, size, INK)
        wall_text(stage, x, start, 1.94, word, size, mix(tone, STEEL[1], 0.15))


def station_pit(stage):
    """Fosse des voies à gauche, piédroit et affiches rétroéclairées."""
    stage.flat(-8.3, -12.7, 6, END, 0, INK)
    for x in (-9.4, -10.9):
        stage.line((x, -1.1, 9.5), (x, -1.1, END), STEEL[2])
    stage.side(-12.6, 6, END, -1.1, 1.7, CONCRETE[1])
    for z0, tones in ((12.2, VIOLET), (17.0, GOLD), (23.0, CYAN), (28.6, MAGENTA)):
        stage.side(-12.3, z0 - 0.3, z0 + 3.4, 0.3, 3.3, INK)
        stage.side(-12.3, z0, z0 + 3.1, 0.55, 3.05, tones[1])
        rays = [(-12.3, 1.5 + 1.25 * math.sin(a), z0 + 1.55 + 1.35 * math.cos(a)) for a in np.linspace(0, math.pi, 12)]
        stage.shape(rays, mix(tones[1], tones[2], 0.5))
        half_sun = [(-12.3, 1.5 + 0.8 * math.sin(a), z0 + 1.55 + 0.85 * math.cos(a)) for a in np.linspace(0, math.pi, 12)]
        stage.shape(half_sun, tones[3])
        stage.side(-12.3, z0 + 0.4, z0 + 2.7, 1.28, 1.42, tones[3])
        stage.side(-12.3, z0 + 0.7, z0 + 2.4, 0.8, 1.0, tones[2])
        stage.light(-12.2, 1.8, z0 + 1.5, 3.4, 2.6, tones[2], 0.4)


def station_clock(stage):
    """Horloge de quai arrêtée à 06 h 12, et le panneau de la ligne 0."""
    x, h, z = 0.0, 5.0, 19
    stage.line((x, h, z), (x, 7.0, z), INK, 2)
    cx, cy = stage.at(x, h, z)
    if stage.flip > 0:
        fill_ellipse(stage.img, cx, cy, 11, 11, INK)
        fill_ellipse(stage.img, cx, cy, 9.5, 9.5, STEEL[5])
        for k in range(12):
            a = math.radians(k * 30)
            put_px(stage.img, round(cx - 0.5 + math.sin(a) * 7.6), round(cy - 0.5 - math.cos(a) * 7.6), STEEL[1])
        for angle, reach in ((186, 5), (72, 7)):
            a = math.radians(angle)
            draw_line_px(stage.img, round(cx - 0.5), round(cy - 0.5), round(cx - 0.5 + math.sin(a) * reach), round(cy - 0.5 - math.cos(a) * reach), INK)
    stage.light(x, h, z, 2.0, 2.0, STEEL[4], 0.45)
    sign_at(stage, -4.6, 4.3, 22, "LIGNE 0", CYAN[3], FONT_3X5, strength=0.35)
    sign_at(stage, 0, 4.25, 33, "SORTIE", GREEN[2], FONT_3X5, strength=0.3)


def metro_scene(stage):
    station_vault(stage)
    far_wall(stage)
    station_pit(stage)
    metro_train(stage, random.Random(7))
    for k, (x, h, z) in reversed(list(enumerate(TUBES))):
        stage.line((x, h, z), (x, h, z + 2.2), INK, 3 if z < 14 else 2)
        if k not in DEAD_TUBES:
            stage.line((x, h - 0.08, z), (x, h - 0.08, z + 2.2), STEEL[5])
            stage.light(x, h, z + 1, 1.7, 1.1, STEEL[4], 0.4)
    station_clock(stage)


TRAVELLERS = {
    "mallette": [
        "....###....", "...#####...", "...#####...", "...#####...", "....###....", "..#######..", ".#########.", ".#########.",
        ".#########.", ".#########.", ".##.###.##.", ".##.###.##.", ".##.###.##.", ".##.###.##.", ".##.###.##.", "..#.###.##.",
        "....###..#.", "...#####.#.", "...##.######", "...##.######", "...##.######", "...##.##....", "...##.##....", "...##.##....",
        "...##.##....", "..###.###...",
    ],
    "manteau": [
        "....###....", "...#####...", "..######...", "..######...", "..#####....", "...###.....", "..######...", ".########..",
        ".########..", ".########..", ".########..", ".##.####.#.", ".##.####.#.", ".#..####.#.", ".#..####.#.", "...######..",
        "...######..", "..#######..", "..########.", "..########.", "..########.", "...##.##...", "...##.##...", "...##.##...",
        "...##.##...", "..###.###..",
    ],
}


def traveller(img, x, foot, kind, strength):
    """Voyageur rémanent : silhouette translucide aux franges cyan et magenta, qui s'efface vers les pieds."""
    shape = np.zeros((BH, BW), np.float32)
    rows = TRAVELLERS[kind]
    for r, bits in enumerate(rows):
        for c, bit in enumerate(bits):
            if bit == "#":
                shape[foot - len(rows) + r, x + c] = strength * (1.15 - 0.6 * r / len(rows))
    screen(img, CYAN[2], np.roll(shape, -1, 1) * 0.55)
    screen(img, MAGENTA[2], np.roll(shape, 1, 1) * 0.55)
    screen(img, STEEL[4], shape * 0.45)


def metro_background():
    """Station fantôme de la ligne 0 : voûte carrelée, rame taguée, horloge arrêtée, fissure et rémanents."""
    vy, eye, focal = 100, 2.5, 300
    view = (240, vy, eye, focal, METRO_FOG, 9, 38)
    far = np.zeros((BH, BW, 3), np.float32) + rgb(INK)
    side, z = ground(view)
    grain = noise(side * 2.6, z * 1.2, 41, 4)
    base = grade(0.34 + 0.40 * grain, [INK, CONCRETE[0], mix(CONCRETE[0], CONCRETE[1], 0.5), CONCRETE[1], mix(CONCRETE[1], CONCRETE[2], 0.5)])
    slab = (np.abs(side / 1.4 - np.round(side / 1.4)) * 1.4 < z / focal * 0.5) | (np.abs(z / 1.4 - np.round(z / 1.4)) * 1.4 < z * z / 1700)
    base[slab & (z < 26)] = rgb(INK)
    strip_ = np.abs(np.abs(side) - 7.3) < 0.32
    base[strip_] = np.where(((np.floor(side * 5) + np.floor(z * 2.4)) % 2 == 0)[..., None], rgb(GOLD[2]), rgb(GOLD[1]))[strip_]
    base[np.abs(np.abs(side) - 8.0) < 0.12] = rgb(STEEL[4])
    pool = (noise(side * 0.4 + 5.5, z * 0.26, 52, 4) > 0.58) & (np.abs(side) < 6.8)
    base[pool & ~np.roll(pool, 1, 0)] = rgb(CONCRETE[3])
    img = compose(view, far, metro_scene, base, np.full((BH, BW), 0.5), pool, 0.8, start=vy + 22)
    glow(img, 266, 88, 62, 62, VIOLET[1], 0.75, 1.6)
    glow(img, 262, 126, 96, 15, VIOLET[1], 0.7, 1.4)
    for figure in ((199, 128, "mallette", 0.8), (287, 129, "manteau", 0.85), (307, 126, "mallette", 0.55), (216, 125, "manteau", 0.5)):
        traveller(img, *figure)
    rift(img, [(276, 54), (269, 66), (273, 72), (263, 84), (269, 90), (259, 104), (264, 109), (260, 120)], 2.8)
    return finish(img)


# ---------------------------------------------------------------- Fond : l'Hôpital
HOSPITAL_FOG = mix(CYAN[0], CONCRETE[1], 0.45)
CLINIC = [NIGHT[0], CONCRETE[0], CONCRETE[1], mix(CONCRETE[2], CYAN[0], 0.25), mix(CONCRETE[3], CYAN[1], 0.18),
          mix(CONCRETE[4], CYAN[1], 0.15), mix(STEEL[3], CYAN[3], 0.12), STEEL[4], STEEL[5]]
PLINTH = [mix(TEAL[0], INK, 0.5), TEAL[0], mix(TEAL[0], TEAL[1], 0.5), TEAL[1], mix(TEAL[1], TEAL[2], 0.5)]
WARD, WARD_H, WARD_END = 8.8, 5.2, 26
PANELS = [(x, z, k) for z, row in ((9.6, (1, 0)), (13.2, (0.35, 1)), (16.8, (1, 1)), (20.4, (0, 0.8)), (24.0, (1, 1))) for x, k in zip((-4.2, 4.2), row)]


def ward_shell(stage):
    """Plafond à dalles et pavés lumineux, murs carrelés, soubassement turquoise."""
    x, h, z, sides, top, shown = room(stage, WARD, WARD_H, WARD_END)
    foot = z / stage.focal
    lamps = [(px, WARD_H - 0.6, pz, k) for px, pz, k in PANELS]
    light = lamps_at(lamps, x, h, z, 5.0)
    grime = noise((x + z) / 1.7, h / 1.1 + z / 9, 19, 4)
    value = 0.20 + 0.42 * light - 0.22 * (grime - 0.4)
    across = np.where(sides, z, x)
    course = grid_lines(h, 0.42, foot) | grid_lines(across, 0.42, foot)
    slab = grid_lines(x + 0.6, 1.2, foot * 1.2) | grid_lines(z, 1.2, foot * 1.6)
    value = np.where(np.where(top, slab, course & (z < 19)), value - 0.09, value)
    fallen = top & (rnd(np.floor((x + 0.6) / 1.2).astype(int), np.floor(z / 1.2).astype(int), 4) < 0.05)
    tone = grade(np.where(fallen, 0.12, value), CLINIC)
    low = ~top & (h < 1.15)
    tone[low] = grade(value * 1.05, PLINTH)[low]
    tone[~top & (np.abs(h - 1.2) < 0.06 + foot * 0.4)] = rgb(CLINIC[6])
    for px, pz, k in PANELS:
        lit = top & (np.abs(x - px) < 1.15) & (np.abs(z - pz) < 0.6)
        tone[lit] = rgb(WHITE if k == 1 else STEEL[4] if k > 0.5 else CONCRETE[3] if k else CONCRETE[2])
        if k:
            stage.light(px, WARD_H, pz, 2.6, 1.0, STEEL[4], 0.45 * k)
    paint_room(stage, tone, z, shown)


def ward_windows(stage):
    """Baies de gauche : la nuit rose de la ville, la pluie sur les vitres."""
    rng = random.Random(3)
    for z0 in (22.0, 17.4, 12.8, 8.2):
        z1 = z0 + 3.0
        stage.side(-WARD, z0 - 0.2, z1 + 0.2, 1.45, 4.35, CLINIC[2])
        for k, tone in enumerate((mix(MAGENTA[1], VIOLET[1], 0.4), VIOLET[1], mix(VIOLET[0], VIOLET[1], 0.5), VIOLET[0], NIGHT[1])):
            stage.side(-WARD, z0, z1, 1.6 + k * 0.52, 1.6 + (k + 1) * 0.52, tone)
        z = z0
        while z < z1:
            wide = rng.uniform(0.25, 0.6)
            stage.side(-WARD, z, min(z1, z + wide), 1.6, 1.6 + rng.uniform(0.3, 1.3), NIGHT[0])
            if rng.random() < 0.6:
                h = 1.75 + rng.random() * 0.4
                stage.side(-WARD, z + 0.08, min(z1, z + 0.2), h, h + 0.14, rng.choice(WINDOWS))
            z += wide
        for part in (0.0, 0.5, 1.0):
            stage.line((-WARD, 1.6, z0 + 3 * part), (-WARD, 4.2, z0 + 3 * part), CLINIC[5])
        stage.line((-WARD, 3.2, z0), (-WARD, 3.2, z1), CLINIC[4])
        stage.line((-WARD, 1.5, z0 - 0.2), (-WARD, 1.5, z1 + 0.2), CLINIC[6])
        stage.light(-WARD, 2.7, z0 + 1.5, 3.0, 2.2, VIOLET[2], 0.35)


def ward_right_wall(stage):
    """Mur de droite : porte à hublots, négatoscopes, inscription du bloc 14."""
    z0 = 10.4
    stage.side(WARD, z0 - 0.2, z0 + 2.6, 0, 3.1, CLINIC[1])
    stage.side(WARD, z0, z0 + 2.4, 0, 2.95, PLINTH[2])
    stage.side(WARD, z0, z0 + 2.4, 0, 0.7, PLINTH[1])
    stage.line((WARD, 0, z0 + 1.2), (WARD, 2.95, z0 + 1.2), INK)
    for part in (0.6, 1.8):
        pane = [(WARD, 2.05 + 0.3 * math.sin(a), z0 + part + 0.3 * math.cos(a)) for a in np.linspace(0, math.tau, 12)]
        stage.shape(pane, PLINTH[4])
    for z0 in (14.4, 16.9):
        stage.side(WARD, z0 - 0.15, z0 + 2.15, 1.5, 3.3, INK)
        stage.side(WARD, z0, z0 + 2.0, 1.65, 3.15, CYAN[3])
        skull = [(WARD, 2.5 + 0.5 * math.sin(a), z0 + 1.0 + 0.55 * math.cos(a)) for a in np.linspace(0, math.tau, 14)]
        stage.shape(skull, CYAN[1])
        stage.shape([(x, 2.56 + (h - 2.5) * 0.76, z0 + 1.0 + (z - z0 - 1.0) * 0.76) for x, h, z in skull], CYAN[2])
        for way in (-1, 1):  # les deux hémisphères et leurs replis
            for h in (2.4, 2.56, 2.72):
                stage.line((WARD, h, z0 + 1.0 + way * 0.12), (WARD, h + 0.08, z0 + 1.0 + way * 0.3), CYAN[3])
        stage.line((WARD, 2.2, z0 + 1.0), (WARD, 2.95, z0 + 1.0), CYAN[1])
        stage.side(WARD, z0 + 0.75, z0 + 1.25, 1.68, 2.1, CYAN[1])
        stage.light(WARD, 2.4, z0 + 1, 3.0, 2.2, CYAN[2], 0.5)
    sign_at(stage, 7.6, 4.2, 17.6, "BLOC 14", VIOLET[3], FONT_3X5, strength=0.35)


def memory_vat(stage, x, z, broken):
    """Cuve à mémoire de HELIA : socle blanc et or, verre, cristal suspendu ; l'autre est crevée."""
    for h0, h1, half, tone in ((0, 0.55, 1.15, STEEL[2]), (3.75, 4.3, 1.1, STEEL[2])):
        stage.front(x - half, x + half, h0, h1, z, tone)
        stage.front(x - half, x - half * 0.5, h0, h1, z, STEEL[4])
        stage.front(x - half, x + half, h1 - 0.12, h1, z, GOLD[3])
    stage.front(x - 0.12, x + 0.12, 4.3, WARD_H, z, CONCRETE[1])
    glass = [NIGHT[1], NIGHT[2], NIGHT[1]] if broken else [CYAN[1], CYAN[2], CYAN[1]]
    for k, tone in enumerate(glass):
        stage.front(x - 0.9 + k * 0.6, x - 0.3 + k * 0.6, 0.55, 3.75, z, tone)
    stage.front(x - 0.82, x - 0.7, 0.7, 3.6, z, STEEL[4] if broken else CYAN[4])
    if broken:
        for points in (((-0.6, 3.6), (0.1, 2.6), (-0.3, 1.9), (0.4, 0.8)), ((0.1, 2.6), (0.7, 2.9)), ((-0.3, 1.9), (-0.8, 1.5))):
            for a, b in zip(points, points[1:]):
                stage.line((x + a[0], a[1], z), (x + b[0], b[1], z), STEEL[5])
        return
    stage.shape([(x, 3.1, z), (x + 0.42, 2.3, z), (x, 1.3, z), (x - 0.42, 2.3, z)], WHITE)
    stage.shape([(x, 3.1, z), (x + 0.42, 2.3, z), (x, 1.3, z)], MAGENTA[3])
    for k in range(7):
        stage.front(x - 0.6 + (k * 0.37) % 1.2, x - 0.5 + (k * 0.37) % 1.2, 0.8 + k * 0.4, 0.9 + k * 0.4, z, WHITE)
    stage.light(x, 2.2, z, 4.6, 4.0, CYAN[2], 0.6)


def hospital_bed(stage, way, z, blanket):
    """Lit médicalisé, tête au mur : roulettes, matelas, couverture, oreiller, barrière, potence à perfusion."""
    head, foot = way * 8.5, way * 6.2
    for x in (way * 6.4, way * 8.2):
        stage.line((x, 0.1, z), (x, 0.55, z), STEEL[2])
        stage.front(x - 0.1, x + 0.1, 0, 0.14, z, INK)
    stage.flat(foot, head, z, z + 1.1, 0.92, STEEL[4])
    stage.flat(foot, way * 7.6, z, z + 1.1, 0.95, mix(blanket, STEEL[4], 0.3))
    stage.flat(way * 7.8, way * 8.35, z + 0.15, z + 0.95, 1.02, WHITE)
    stage.front(foot, head, 0.52, 0.62, z, STEEL[2])
    stage.front(foot, head, 0.62, 0.92, z, STEEL[3])
    stage.front(foot, way * 7.6, 0.5, 0.95, z, blanket)
    for k in range(4):
        stage.line((way * (6.35 + k * 0.33), 0.55, z), (way * (6.35 + k * 0.33), 0.92, z), mix(blanket, INK, 0.35))
    stage.line((way * 6.6, 1.15, z), (way * 7.5, 1.15, z), STEEL[3])
    stage.front(foot - way * 0.05, foot + way * 0.05, 0.4, 1.2, z, STEEL[2])
    stage.front(head - way * 0.05, head + way * 0.05, 0.4, 1.55, z, STEEL[2])
    stage.line((way * 5.8, 0, z), (way * 5.8, 2.3, z), STEEL[3])
    stage.front(way * 5.8, way * 6.05, 1.75, 2.25, z, CYAN[3])
    stage.light(way * 5.9, 2.0, z, 1.2, 1.2, CYAN[2], 0.4)


def curtain(stage, x0, x1, z, tones):
    """Rideau d'hôpital plissé sur son rail."""
    folds = 9
    for k in range(folds):
        a, b = x0 + (x1 - x0) * k / folds, x0 + (x1 - x0) * (k + 1) / folds
        stage.front(a, b, 0.35 + 0.05 * (k % 2), 3.1, z, tones[k % len(tones)])
    stage.line((x0 - 0.3, 3.15, z), (x1 + 0.3, 3.15, z), STEEL[4])


def surgical_lamp(stage, x, h, z):
    """Scialytique suspendu : couronne de lentilles, dernier œil allumé du service."""
    stage.line((x + 1.5, WARD_H, z), (x + 1.5, h + 0.7, z), STEEL[2], 2)
    stage.line((x + 1.5, h + 0.7, z), (x, h + 0.25, z), STEEL[3], 2)
    cx, cy = (round(c) for c in stage.at(x, h, z))
    up = -stage.flip
    stage.d.ellipse([cx - 27, cy - 6 + up * 2, cx + 27, cy + 6 + up * 2], fill=STEEL[1])
    stage.d.ellipse([cx - 27, cy - 6, cx + 27, cy + 6], fill=STEEL[3])
    stage.d.ellipse([cx - 25, cy - 5, cx + 25, cy + 5], fill=NIGHT[2])
    for dx, dy in ((0, 0), (-15, 0), (15, 0), (-8, -3), (8, -3), (-8, 3), (8, 3)):
        stage.d.ellipse([cx + dx - 4, cy + dy - 1, cx + dx + 4, cy + dy + 1], fill=WHITE)
    stage.light(x, h - 0.2, z, 3.0, 1.9, STEEL[5], 0.5)


def ward_scene(stage):
    """Salle de neurologie : deux cuves, deux lits, un scialytique, les portes du bloc au fond."""
    ward_shell(stage)
    ward_windows(stage)
    ward_right_wall(stage)
    z = WARD_END
    stage.front(-2.3, 2.3, 0, 3.3, z, CLINIC[2])
    for way in (-1, 1):
        stage.front(way * 0.05, way * 1.95, 0, 3.0, z, PLINTH[3])
        stage.front(way * 0.05, way * 1.95, 0, 0.8, z, PLINTH[2])
        stage.front(way * 0.65, way * 1.4, 1.65, 2.4, z, INK)
        stage.front(way * 0.75, way * 1.3, 1.75, 2.3, z, VIOLET[3])
        stage.light(way, 2.0, z, 2.2, 1.6, VIOLET[2], 0.45)
    sign_at(stage, 0, 4.0, z, "NEUROLOGIE", VIOLET[3], FONT_3X5, strength=0.4)
    memory_vat(stage, -5.3, 24.5, False)
    memory_vat(stage, 5.3, 24.5, True)
    curtain(stage, 6.0, 8.6, 20.4, (PLINTH[3], PLINTH[2], PLINTH[4]))
    hospital_bed(stage, 1, 18.0, PLINTH[2])
    curtain(stage, -8.5, -6.4, 21.5, (PLINTH[2], PLINTH[1], PLINTH[3]))
    hospital_bed(stage, -1, 19.0, VIOLET[1])
    surgical_lamp(stage, 1.7, 4.15, 14.5)


def hopital_background():
    """Neurologie de Saint-Lazare, inondée : ligne violette, cuves à mémoire, ville derrière la pluie."""
    vy, eye, focal = 90, 2.8, 300
    view = (240, vy, eye, focal, HOSPITAL_FOG, 10, 60)
    far = np.zeros((BH, BW, 3), np.float32) + rgb(HOSPITAL_FOG)
    side, z = ground(view)
    light = lamps_at([(x, 5, pz, k) for x, pz, k in PANELS], side, 0, z, 9.0)
    grain = noise(side * 1.8, z * 0.9, 29, 4)
    lino = CLINIC[:6]
    base = grade(0.16 + 0.24 * grain + 0.36 * light, lino)
    foot = z / focal
    base[(grid_lines(side + 0.8, 1.6, foot) | grid_lines(z, 1.6, foot * foot * 40)) & (z < 22)] = rgb(CLINIC[1])
    for offset, width, tone, bend in ((0.0, 0.20, VIOLET[2], 99), (0.62, 0.09, mix(CYAN[1], CYAN[2], 0.5), 17.5), (-0.62, 0.09, GOLD[2], 20.0)):
        run = (np.abs(side - offset) < np.maximum(width, foot * 0.6)) & (z < bend)
        turn = (np.abs(z - bend) < width * 1.4) & (side * offset > 0) & (np.abs(side) > 0.6)
        base[run | turn] = rgb(tone)
    pool = noise(side * 0.30 + 3.3, z * 0.20 + 1.7, 94, 4) > 0.49
    base[pool & ~np.roll(pool, 1, 0)] = rgb(CLINIC[5])
    img = compose(view, far, ward_scene, base, np.full((BH, BW), 0.45), pool, 0.9, start=vy + 32)
    x, y = grid(img)
    haze(img, HOSPITAL_FOG, 0.22 * np.exp(-((y - 118) / 14) ** 2) * (0.5 + noise(x / 60, y / 12, 28, 3)))
    return finish(img, [INK, *TEAL])


# ---------------------------------------------------------------- Fond : la Nef
NAVE_FOG = mix(VIOLET[0], NIGHT[1], 0.35)
STONE = [INK, NIGHT[0], NIGHT[1], mix(NIGHT[1], NIGHT[2], 0.5), NIGHT[2], mix(NIGHT[2], VIOLET[1], 0.25), NIGHT[3], mix(NIGHT[3], NIGHT[4], 0.5), NIGHT[4], VIOLET[3]]
NAVE, AISLE, BAY, NAVE_END, SPRING = 7.2, 12.0, 5.5, 38, 8.2  # demi-largeurs, travée, chevet, naissance des voûtes (m)
ROSE = (240, 46, 25)  # rosace, en pixels


def nave_vault(kx, ky, h0):
    """Distance à la voûte en berceau brisé (deux arcs de cercle aplatis)."""
    offset, radius, squash = 2.0, NAVE + 2.0, 0.66
    a = kx ** 2 + (ky / squash) ** 2
    b = np.abs(kx) * offset + ky * (h0 - SPRING) / squash ** 2
    c = offset ** 2 + ((h0 - SPRING) / squash) ** 2 - radius ** 2
    return (-b + np.sqrt(np.maximum(b * b - a * c, 0))) / np.maximum(a, 1e-9)


def nave_shell(stage):
    """Voûte à croisées d'ogives, piles, arcades brisées ouvrant sur les baies de serveurs des bas-côtés."""
    px, py = grid(np.zeros((BH, BW)))
    kx, ky = (px - stage.vx) / stage.focal, stage.flip * (stage.vy - py) / stage.focal
    h0 = stage.flip * stage.eye
    z_wall, z_vault = NAVE / np.maximum(np.abs(kx), 1e-6), nave_vault(kx, ky, h0)
    in_vault = h0 + ky * z_wall > SPRING
    z = np.where(in_vault, z_vault, z_wall)
    end = z >= NAVE_END
    z = np.minimum(z, NAVE_END)
    x, h = kx * z, h0 + ky * z
    foot = z / stage.focal
    bay = (z / BAY) % 1
    from_pillar = np.minimum(bay, 1 - bay) * BAY
    carpet = 1 / (1 + (x ** 2 + h ** 2) / 26.0)
    rose = np.exp(-(NAVE_END - z) / 13.0)
    value = 0.17 + 0.30 * carpet + 0.36 * rose + 0.14 * (noise(z * 1.1 + x, h * 0.9, 57, 3) - 0.5)
    course = ~in_vault & (grid_lines(h, 0.7, foot) | grid_lines(z + 0.8 * (np.floor(h / 0.7) % 2), 1.6, foot * 1.4)) & (z < 24)
    value = np.where(course, value - 0.07, value)
    rib = in_vault & ((from_pillar < 0.30 + foot) | (np.abs(np.abs(2 * bay - 1) - np.abs(x) / NAVE) < 0.045 + foot * 0.12) | (np.abs(x) < 0.16 + foot * 0.6))
    value = np.where(rib, value + 0.20, value)
    arch = 5.0 + 3.0 * np.sqrt(np.clip(1 - (np.abs(2 * bay - 1) / 0.76) ** 1.7, 0, 1))
    opening = ~in_vault & ~end & (from_pillar > 0.66) & (h < arch)
    moulding = ~in_vault & ~end & (from_pillar > 0.50) & (h < arch + 0.38) & ~opening
    round_ = np.cos(np.clip((bay * BAY + 0.66) % BAY / 1.32 * 2 - 1, -1, 1) * 1.25)
    pillar = ~in_vault & ~end & (from_pillar < 0.66)
    value = np.where(pillar, value * (0.35 + 1.15 * round_) + 0.04, value)
    collar = pillar & ((np.abs(h - 5.0) < 0.16 + foot) | (np.abs(h - SPRING) < 0.16 + foot) | (h < 0.55))
    value = np.where(collar, value + 0.17, value)
    value = np.where(moulding, value + 0.20, value)
    tone = grade(value, STONE)
    side = np.sign(kx)
    z_back = AISLE / np.maximum(np.abs(kx), 1e-6)
    h_back = h0 + ky * z_back
    rack, shelf = np.floor(z_back / 0.30).astype(int), np.floor(h_back / 0.21).astype(int)
    frame = (z_back / 1.8 % 1 < 0.12) | (h_back / 2.1 % 1 < 0.07)
    led = (rnd(rack * 7 + side.astype(int), shelf, 5) < 0.30) & (z_back / 0.30 % 1 < 0.62) & (h_back / 0.21 % 1 < 0.60)
    racks = np.where(frame[..., None], rgb(INK), rgb(NIGHT[0]))
    lamps = np.array([rgb(CYAN[2]), rgb(CYAN[1]), rgb(VIOLET[2]), rgb(CYAN[3]), rgb(MAGENTA[2]), rgb(GOLD[2])])
    lit = led & ~frame & (h_back < 6.6)
    racks = np.where(lit[..., None], lamps[(rnd(rack, shelf, 9) * 6).astype(int).clip(0, 5)], racks)
    racks = racks + (rgb(NAVE_FOG) - racks) * np.clip(1 - np.exp(-(z_back - 12) / 26), 0, 1)[..., None]
    tone = np.where(opening[..., None], racks, tone)
    glass = ~in_vault & ~end & (h > SPRING + 0.4)
    tone[glass] = rgb(VIOLET[1])
    paint_room(stage, tone, np.where(opening, 0, z), ~end & (h > 0))


def rose_window(stage):
    """Rosace de LED : cœur solaire, pétales violets, cyan et magenta, remplages d'encre."""
    if stage.flip < 0:
        return
    cx, cy, r = ROSE
    canvas = np.zeros((BH, BW, 4), np.float32)
    x, y = grid(canvas)
    d, a = np.hypot(x - cx, y - cy) / r, (np.degrees(np.arctan2(y - cy, x - cx)) + 360 + 15) % 360
    petal = (a // 30).astype(int)
    away = np.abs(a % 30 - 15)
    tones = [np.array([rgb(c) for c in pair]) for pair in ((GOLD[3], GOLD[2]), (MAGENTA[2], VIOLET[2]), (CYAN[2], VIOLET[1]), (GOLD[2], MAGENTA[2]))]
    color = np.where((d < 0.25)[..., None], rgb(GOLD[3]), rgb(INK))
    color = np.where((d < 0.19)[..., None], rgb(WHITE), color)
    for low, high, spread, pair in ((0.30, 0.60, 11.5, tones[1]), (0.66, 0.90, 12.0, tones[2])):
        band = (d > low) & (d < high) & (away < spread)
        color = np.where(band[..., None], pair[petal % 2], color)
    dots = (d > 0.68) & (d < 0.82) & (away < 4.5)
    color = np.where(dots[..., None], rgb(CYAN[4]), color)
    color = np.where(((d > 0.94) & (d < 1.06))[..., None], rgb(GOLD[2]), color)
    canvas[..., :3], canvas[..., 3] = color, d < 1.13
    stage.img.alpha_composite(Image.fromarray((canvas * 255 + 0.5).astype(np.uint8), "RGBA"))


def nave_choir(stage):
    """Chevet : mur, tuyaux d'orgue, lancettes et maître-autel serveur sur ses marches."""
    z = NAVE_END
    outline = [(NAVE * math.cos(a), SPRING + 5.8 * math.sin(a) ** 0.85, z) for a in np.linspace(0, math.pi, 31)]
    stage.shape([(NAVE, 0, z), *outline, (-NAVE, 0, z)], NIGHT[2])
    for way in (-1, 1):
        for k in range(8):
            px = way * (2.7 + k * 0.52)
            top = 6.6 - abs(k - 3.2) * 0.55
            stage.front(px, px + way * 0.40, 1.4, top, z, STEEL[1])
            stage.front(px, px + way * 0.14, 1.4, top, z, mix(GOLD[2], STEEL[2], 0.35))
            stage.front(px + way * 0.08, px + way * 0.32, 1.9, 2.2, z, INK)
    for k, tone in enumerate((CYAN[2], VIOLET[2], CYAN[2])):
        px = -1.5 + k * 1.5
        stage.front(px - 0.45, px + 0.45, 1.2, 3.8, z, tone)
        stage.front(px - 0.12, px + 0.12, 1.2, 3.8, z, CYAN[4])
    for k in range(3):
        stage.front(-3.4 + k * 0.6, 3.4 - k * 0.6, k * 0.3, k * 0.3 + 0.3, z - 3 + k * 0.6, (NIGHT[2], NIGHT[3], NIGHT[4])[k])
        stage.line((-3.4 + k * 0.6, k * 0.3 + 0.3, z - 3 + k * 0.6), (3.4 - k * 0.6, k * 0.3 + 0.3, z - 3 + k * 0.6), CYAN[2])
    stage.front(-1.0, 1.0, 0.9, 2.5, z - 1.4, INK)
    stage.front(-0.75, 0.75, 1.1, 2.3, z - 1.4, WHITE)
    stage.light(0, 1.8, z - 1.4, 5.0, 3.2, CYAN[2], 0.7)


def nave_furniture(stage):
    """Bancs-serveurs, cierges de LED le long du tapis, câbles enroulés aux piles et tendus sous la voûte."""
    rng = random.Random(9)
    for z in (32.0, 28.6, 25.2, 21.8):
        for way in (-1, 1):
            stage.front(way * 2.8, way * 5.9, 0, 1.15, z, NIGHT[1])
            stage.front(way * 2.8, way * 5.9, 0, 0.35, z, INK)
            stage.flat(way * 2.8, way * 5.9, z, z + 0.7, 1.15, NIGHT[3])
            stage.line((way * 2.8, 1.15, z), (way * 5.9, 1.15, z), VIOLET[3])
            for k in range(10):
                px = way * (2.95 + k * 0.29)
                stage.line((px - 0.08, 0.35, z), (px - 0.08, 1.05, z), INK)
                for h in (0.5, 0.8):
                    if rng.random() < 0.6:
                        stage.front(px, px + way * 0.13, h, h + 0.1, z, rng.choice((CYAN[2], CYAN[3], VIOLET[2], CYAN[2])))
    for z in (33.0, 27.0, 21.5, 16.8):
        for way in (-1, 1):
            px = way * 1.9
            stage.line((px, 0, z), (px, 1.5, z), STEEL[3])
            stage.front(px - 0.16, px + 0.16, 1.5, 1.62, z, GOLD[1])
            stage.front(px - 0.06, px + 0.06, 1.62, 2.0, z, GOLD[4])
            stage.light(px, 1.8, z, 1.1, 1.1, GOLD[2], 0.4)
    for index in range(2, 7):
        z = index * BAY
        for way in (-1, 1):
            for turn in range(3):
                base = 0.8 + turn * 1.7
                stage.line((way * NAVE, base, z - 0.62), (way * NAVE, base + 0.9, z + 0.62), INK, 2)
                stage.line((way * NAVE, base + 0.12, z - 0.62), (way * NAVE, base + 1.02, z + 0.62), CYAN[1])
                stage.light(way * NAVE, base + 0.5, z, 0.7, 0.7, CYAN[2], 0.3)
    for z, sag in ((33.0, 1.6), (24.7, 2.0)):
        points = [(k / 10 * NAVE, 8.6 - sag * (1 - (k / 10) ** 2), z) for k in range(-10, 11)]
        for a, b in zip(points, points[1:]):
            stage.line(a, b, INK, 2)
            if int(a[0] * 3) % 3 == 0:
                stage.line(a, a, CYAN[3])


def nave_scene(stage):
    nave_choir(stage)
    rose_window(stage)
    nave_shell(stage)
    nave_furniture(stage)


def nef_background():
    """La Nef : cathédrale devenue centre de données, rosace de LED et tapis de fibres."""
    vy, eye, focal = 104, 2.3, 300
    view = (240, vy, eye, focal, NAVE_FOG, 10, 46)
    far = np.zeros((BH, BW, 3), np.float32) + rgb(NAVE_FOG)
    side, z = ground(view)
    foot = z / focal
    grain = noise(side * 1.6, z * 0.9, 83, 4)
    check = (np.floor(side / 1.5) + np.floor(z / 1.5)) % 2
    base = grade(0.20 + 0.22 * grain + 0.14 * check + 0.20 * np.exp(-(side / 4.5) ** 2), STONE[:7])
    base[(grid_lines(side, 1.5, foot) | grid_lines(z, 1.5, foot * foot * 40)) & (z < 26)] = rgb(INK)
    carpet = np.abs(side) < 1.2
    lane = np.floor((side + 1.2) / 0.2).astype(int)  # douze fibres parcourues d'impulsions
    pulse = noise(lane * 5.3, z * 0.8 + lane * 11.0, 14, 2)
    fibre = np.abs((side + 1.2) / 0.2 % 1 - 0.5) * 0.2 < np.maximum(0.025, foot * 0.35)
    base[carpet] = rgb(mix(CYAN[0], VIOLET[0], 0.35))
    glowing = carpet & fibre & (z < 30)
    base[glowing] = grade(1.6 * pulse - 0.25, [CYAN[0], mix(CYAN[0], CYAN[1], 0.5), CYAN[1], CYAN[2], CYAN[3], CYAN[4]])[glowing]
    base[carpet & (z >= 30)] = rgb(CYAN[1])
    base[np.abs(np.abs(side) - 1.2) < np.maximum(0.05, foot * 0.6)] = rgb(CYAN[2])
    img = compose(view, far, nave_scene, base, np.full((BH, BW), 0.62), np.zeros((BH, BW), bool), 0.5, stretch=6, start=vy + 18)
    x, y = grid(img)
    cx, cy, r = ROSE
    window = img[cy - r - 3:cy + r + 4, cx - r - 3:cx + r + 4].copy()
    for tone, reach, strength in ((VIOLET[2], 4.2, 0.60), (MAGENTA[2], 2.4, 0.45)):
        glow(img, cx, cy, r * reach, r * reach, spill(tone), strength, 1.6)
    angle, d = np.arctan2(y - cy, x - cx), np.hypot(x - cx, y - cy)
    shaft = np.clip(noise(angle * 7 + 40, np.zeros_like(angle), 66, 3) - 0.46, 0, 1) * 3.2
    screen(img, VIOLET[2], 0.45 * shaft * (y > cy) * np.exp(-((d - 60) / 70) ** 2) * (d > r))
    lit = d < r * 1.06  # la rosace éclaire, elle ne reçoit pas son propre halo
    img[lit] = window[lit[cy - r - 3:cy + r + 4, cx - r - 3:cx + r + 4]]
    for zk in np.arange(9, 36, 2.0):
        glow(img, 240, vy + eye * focal / zk, 760 / zk, 70 / zk, CYAN[1], 0.11, 1.4)
    haze(img, NAVE_FOG, 0.25 * np.exp(-((y - 116) / 12) ** 2) * (0.4 + noise(x / 50, y / 12, 38, 3)))
    return finish(img)


# ---------------------------------------------------------------- Fond : la Tour
HALL_FOG = mix(NIGHT[2], VIOLET[1], 0.35)
MARBLE = [NIGHT[2], CONCRETE[2], CONCRETE[3], CONCRETE[4], *CREAM]
HALL, HALL_H, HALL_END = 9.6, 9.6, 26
HANGING_SUN = (240, -34, 62)  # soleil suspendu : seul le bas dépasse dans le cadre


def city_below(img, horizon):
    """La ville vue de très haut : avenues en points de lumière, quartiers inégaux, bras de mer noir."""
    x, y = grid(img)
    z = 90000.0 / np.maximum(y - horizon, 0.8)
    street_x, street_z = (x - 240) * z / 300 / 520, z / 900
    town = noise(street_x * 0.35 + 7, street_z * 0.5 + 2, 44, 4)
    ground_tone = grade(0.25 + 0.9 * (town - 0.4), [INK, NIGHT[0], NIGHT[1], mix(NIGHT[1], VIOLET[0], 0.5), VIOLET[0]])
    below = y > horizon
    img[below] = ground_tone[below]
    land = below & (town > 0.42)
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
    spark = rnd(xi, yi, 17)
    avenue = np.abs(street_x - np.round(street_x)) < 0.045 + z / 160000
    ring_road = np.abs(street_z - np.round(street_z)) < 0.05
    tones = np.array([rgb(c) for c in (GOLD[1], GOLD[2], GOLD[1], GOLD[3], ORANGE[1], GOLD[2], CYAN[2], MAGENTA[1])])
    lit = land & (spark < np.where(avenue | ring_road, 0.60, 0.05 + 0.35 * np.clip(town - 0.46, 0, 1)))
    img[lit] = tones[(rnd(xi, yi, 23) * np.where(avenue, 6, 8)).astype(int).clip(0, 7)][lit]


def hanging_sun(img):
    """Soleil artificiel suspendu dans la verrière : calotte d'or fêlée, anneaux de réglage, bras."""
    cx, cy, r = HANGING_SUN
    x, y = grid(img)
    d = np.hypot(x - cx, y - cy)
    a = np.degrees(np.arctan2(y - cy, x - cx))
    for tone, reach, strength in ((MAGENTA[1], 3.6, 0.45), (ORANGE[1], 2.6, 0.55), (GOLD[2], 1.9, 0.6)):
        glow(img, cx, cy, r * reach, r * reach, tone, strength, 1.5)
    ring = np.abs(d - r - 21) < 2.6
    img[ring] = grade(0.75 - (d - r - 18.4) / 7, [GOLD[0], GOLD[1], GOLD[2], GOLD[3]])[ring]
    img[ring & (a % 7.5 < 1.0)] = rgb(GOLD[0])
    img[(np.abs(d - r - 21) < 1.0) & (np.abs(a % 15 - 7.5) < 1.3)] = rgb(WHITE)
    img[np.abs(d - r - 9) < 0.9] = rgb(GOLD[2])
    for angle in (42, 70, 110, 138):
        strut = (np.abs(a - angle) < 1.1) & (d > r) & (d < r + 19)
        img[strut] = rgb(GOLD[1])
    slat = ((y - cy) > r * 0.66) & ((y - cy) % 5 < 1.2)
    disc = d < r
    img[disc] = grade(np.where(slat, 0.42, 1.02 - 0.55 * (d / r) ** 5), [GOLD[1], GOLD[2], GOLD[3], GOLD[4], WHITE])[disc]
    rift(img, [(262, 0), (256, 9), (259, 15), (248, 24), (250, 33), (243, 44), (245, 52)], 3.4)


def half_sun_logo(stage, x, h, z, size, tone):
    """Logo HELIA : demi-soleil à rayons au-dessus d'une ligne."""
    stage.shape([(x + size * 0.5 * math.cos(a), h + size * 0.5 * math.sin(a), z) for a in np.linspace(0, math.pi, 12)], tone)
    stage.line((x - size, h - size * 0.22, z), (x + size, h - size * 0.22, z), tone)
    for k in range(5):
        a = math.pi * (k + 0.5) / 5
        stage.line((x + size * 0.7 * math.cos(a), h + size * 0.7 * math.sin(a), z), (x + size * 1.02 * math.cos(a), h + size * 1.02 * math.sin(a), z), tone)


def hall_column(stage, x, z):
    """Colonne de marbre cannelée, bague d'or et filet de lumière."""
    for k, tone in enumerate((STEEL[5], STEEL[4], STEEL[4], STEEL[3], STEEL[2], CONCRETE[4])):
        stage.front(x - 0.6 + k * 0.2, x - 0.4 + k * 0.2, 0, HALL_H, z, tone)
    for h0, h1, half, tone in ((0, 0.35, 0.8, STEEL[3]), (0.35, 0.48, 0.72, GOLD[2]), (5.6, 5.74, 0.66, GOLD[2]), (5.9, 5.98, 0.64, GOLD[1])):
        stage.front(x - half, x + half, h0, h1, z, tone)
    stage.front(x - 0.07, x + 0.07, 0.7, 5.4, z, GOLD[4])
    stage.light(x, 3.0, z, 1.8, 4.4, GOLD[2], 0.12)


def white_tree(stage, x, z, seed):
    """Arbre sculpté blanc dans son bac, feuilles d'or."""
    rng = random.Random(seed)
    stage.front(x - 1.0, x + 1.0, 0, 0.75, z, STEEL[3])
    stage.front(x + 0.45, x + 1.0, 0, 0.75, z, STEEL[2])
    stage.line((x - 1.0, 0.75, z), (x + 1.0, 0.75, z), GOLD[3])

    def branch(px, ph, angle, length, width):
        qx, qh = px + math.cos(angle) * length, ph + math.sin(angle) * length
        stage.line((px, ph, z), (qx, qh, z), STEEL[5] if angle > math.pi / 2 else STEEL[4], width)
        if length < 0.42:
            for _ in range(6):
                gx, gh = qx + rng.gauss(0, 0.2), qh + rng.gauss(0.08, 0.17)
                stage.line((gx, gh, z), (gx + 0.09, gh, z), rng.choice((GOLD[3], GOLD[4], STEEL[5], STEEL[4], STEEL[3])))
            return
        for turn in (-0.55, 0.12, 0.6):
            branch(qx, qh, angle + turn * rng.uniform(0.7, 1.2), length * rng.uniform(0.62, 0.76), max(1, width - 1))

    branch(x, 0.75, math.pi / 2 + rng.uniform(-0.08, 0.08), 1.15, 3)


def hall_scene(stage):
    """Cage de verre à montants d'or, colonnes, bannières et arbres blancs."""
    for h in (0.0, 3.4, 6.8):
        stage.line((-HALL, h, HALL_END), (HALL, h, HALL_END), GOLD[1] if h else GOLD[2], 1 if h else 2)
        for way in (-1, 1):
            stage.line((way * HALL, h, 6), (way * HALL, h, HALL_END), GOLD[1] if h else GOLD[2])
    for k in range(-3, 4):
        stage.line((k * 3.2, 0, HALL_END), (k * 3.2, HALL_H, HALL_END), GOLD[1])
    for z in (9.5, 12.5, 15.5, 18.5, 21.5):
        for way in (-1, 1):
            stage.line((way * HALL, 0, z), (way * HALL, HALL_H, z), GOLD[1])
    for way in (-1, 1):
        x = way * 6.4
        stage.front(x - 1.0, x + 1.0, 2.2, 7.6, HALL_END - 0.6, STEEL[4])
        stage.front(x + 0.55, x + 1.0, 2.2, 7.6, HALL_END - 0.6, STEEL[3])
        stage.line((x - 1.0, 2.2, HALL_END - 0.6), (x + 1.0, 2.2, HALL_END - 0.6), GOLD[2])
        half_sun_logo(stage, x, 5.2, HALL_END - 0.6, 0.72, GOLD[0])
        if stage.flip > 0:
            tx, ty = stage.at(x, 3.7, HALL_END - 0.6)
            text(stage.img, round(tx) - 9, round(ty), "AUBE+", GOLD[0], FONT_3X5)
        hall_column(stage, way * 8.9, 21.5)
        white_tree(stage, way * 7.0, 18.5, 5 + way)
        hall_column(stage, way * 8.9, 14.0)
        hall_column(stage, way * 8.9, 9.5)


def tour_background():
    """Sommet de la Tour HELIA : verrière sur la ville endormie, marbre incrusté d'or, soleil fêlé."""
    vy, eye, focal = 92, 2.6, 300
    view = (240, vy, eye, focal, HALL_FOG, 11, 24)
    far = veil(BW, BH, vy, (240, -10), 0.55, 0.95, 4)
    glow(far, 240, vy, 330, 30, VIOLET[1], 0.7, 1.3)
    city_below(far, vy)
    haze(far, VIOLET[0], 0.75 * np.exp(-((grid(far)[1] - vy) / 7) ** 2))
    side, z = ground(view)
    foot = z / focal
    cloudy = noise(side * 0.8 + 11, z * 0.5, 63, 5)
    pool_light = np.exp(-((side / 6.5) ** 2 + ((z - 13) / 7.5) ** 2))
    base = grade(0.30 + 0.15 * cloudy + 0.36 * pool_light, MARBLE)
    vein = (np.abs(noise(side * 0.55 + 3, z * 0.42 + 8, 27, 5) - 0.5) < 0.006 + foot * 0.03) & (z < 20)
    base[vein] = base[vein] * 0.84
    base[(grid_lines(side + 1.2, 2.4, foot) | grid_lines(z, 2.4, foot * foot * 40)) & (z < 25)] *= 0.72
    ahead = z - 12.6  # médaillon : logo de HELIA, le demi-soleil au-delà de sa ligne
    r = np.hypot(side, ahead)
    angle = np.degrees(np.arctan2(ahead, side))
    inlay = (np.abs(r - 4.6) < 0.05 + foot * 0.6) | (np.abs(r - 4.15) < 0.02 + foot * 0.5) | (r < 1.7) & (ahead > 0.2)
    inlay |= (np.abs(ahead + 0.35) < foot * foot * 26) & (r < 3.5) | (np.abs(angle % 30 - 15) < 3.2) & (r > 2.2) & (r < 3.7) & (ahead > 0.2)
    inlay |= (np.abs(np.abs(side) - 5.4) < 0.05 + foot * 0.5) | (np.abs(side) < foot * 0.9) & (r > 4.6)
    base[inlay] = rgb(GOLD[2])
    img = compose(view, far, hall_scene, base, np.full((BH, BW), 0.40), np.zeros((BH, BW), bool), 0.4, stretch=6,
                  start=(np.abs(side) < HALL) & (z < HALL_END))
    hanging_sun(img)
    return finish(img, CREAM)


# ---------------------------------------------------------------- Effets visuels (16 images de 64x64)
# Chaque image reste 60 ms à l'écran : silhouettes franches et aplats, aucun flou.
CELL, MID = 64, 31.5
ASH = [(k, k, k, 255) for k in (112, 158, 204, 236, 255)]  # le moteur teinte l'impact à la couleur de l'arme
PLASMA = [VIOLET[1], MAGENTA[1], MAGENTA[2], ORANGE[2], GOLD[2], GOLD[3], GOLD[4], WHITE]
SKULL = [
    "......#######......", "....###########....", "...#############...", "..###############..", ".#################.",
    ".#################.", ".#################.", ".###xxxx###xxxx###.", ".##xxxxxx#xxxxxx##.", ".##xxooxx#xxooxx##.",
    ".##xxooxx#xxooxx##.", ".###xxxx###xxxx###.", "..#######x#######..", "...#####xxx#####...", "....###########....",
    "....#x##x#x##x#....", "....#x##x#x##x#....", ".....#########.....",
]


def cell():
    """Image d'effet vide et ses coordonnées centrées (x, y, rayon, angle)."""
    y, x = np.mgrid[0:CELL, 0:CELL] - MID
    return np.zeros((CELL, CELL, 4), np.uint8), x, y, np.hypot(x, y), np.arctan2(y, x)


def stamp(img, mask, color, alpha=255):
    img[mask] = (*color[:3], alpha)


def bands(img, value, tones):
    """Champ 0..1 en aplats nets, du ton sombre au bord au ton clair au cœur."""
    for k, tone in enumerate(tones):
        stamp(img, value > k / len(tones), tone)


def around(a, scale, seed):
    """Bruit 0..1 qui se referme sur le tour d'un cercle."""
    return noise(np.cos(a) * scale + 20, np.sin(a) * scale + 20, seed, 3)


def spike(x, y, angle, length, width):
    """Champ 0..1 d'une pointe effilée partie du centre."""
    u, v = x * math.cos(angle) + y * math.sin(angle), y * math.cos(angle) - x * math.sin(angle)
    return np.where((u > 0) & (u < length), 1 - np.abs(v) / (width * np.clip(1 - u / length, 1e-3, 1)), 0)


def trail(img, angle, r0, r1, tones, head=1):
    """Étincelle : traînée qui s'éclaircit jusqu'à sa tête carrée."""
    steps = max(2, round(r1 - r0))
    for k in range(steps):
        x, y = round(MID + math.cos(angle) * (r0 + k)), round(MID + math.sin(angle) * (r0 + k))
        size = head if k >= steps - 2 else 1
        img[max(0, y):y + size, max(0, x):x + size] = tones[k * len(tones) // steps]


def sparks(img, count, seed, near, far, length, tones, head=1):
    """Gerbe d'étincelles réparties sur le tour, distances et longueurs inégales."""
    rng = random.Random(seed)
    for k in range(count):
        tip = rng.uniform(near, far)
        trail(img, (k + rng.uniform(-0.3, 0.3)) * math.tau / count, tip - length * rng.uniform(0.5, 1), tip, tones, head)


def impact_frames():
    """Impact laser : éclair en étoile, choc qui s'ouvre, dernières étincelles."""
    img, x, y, r, a = cell()
    stamp(img, r < 17, ASH[1], 120)
    star = np.maximum.reduce([spike(x, y, k * math.pi / 4 + tilt, length, width) for k, length, width, tilt in (
        (0, 31, 5.5, 0), (4, 31, 5.5, 0), (2, 24, 5, 0), (6, 24, 5, 0), (1, 19, 4, 0.12), (3, 17, 4, 0.1), (5, 19, 4, 0.12), (7, 17, 4, 0.1))])
    bands(img, np.maximum(star, 1.25 - r / 10), ASH[1:])
    sparks(img, 7, 4, 20, 27, 5, ASH[2:], 2)
    flash = img
    img, x, y, r, a = cell()
    shock = 1 - np.abs(r - 20.5) / (1.2 + 4.2 * around(a, 1.6, 7))
    bands(img, np.where(around(a, 2.4, 3) > 0.36, shock, 0), ASH)
    bands(img, np.maximum.reduce([spike(x, y, 0.35 + k * math.tau / 5, 15, 3.4) for k in range(5)] + [1.2 - r / 5]), ASH[1:])
    sparks(img, 13, 9, 24, 31, 11, ASH, 2)
    burst = img
    img, x, y, r, a = cell()
    bands(img, np.where(around(a, 2.6, 12) > 0.53, 1 - np.abs(r - 27) / 1.3, 0), ASH[:3])
    sparks(img, 11, 15, 20, 30, 5, ASH[:4], 1)
    bands(img, np.maximum.reduce([spike(x, y, 0.35 + k * math.pi / 2, 8, 1.8) for k in range(4)]), ASH[1:4])
    return [flash, burst, img]


def plasma_frames():
    """Explosion plasma : boule blanche, lobes qui se creusent, lambeaux violets."""
    img, x, y, r, a = cell()
    ball = 1.12 - r / (17 + 9 * (around(a, 2.2, 31) - 0.5))
    rays = np.maximum.reduce([spike(x, y, 0.2 + k * math.tau / 7, 30 - 5 * (k % 2), 4.5) for k in range(7)]) * 0.62
    bands(img, np.maximum(ball, rays), PLASMA)
    stamp(img, (np.abs(y) < 1) & (np.abs(x) < 31), WHITE)  # éclat horizontal, comme dans un objectif
    flash = img
    img, x, y, r, a = cell()
    lumps = noise(x / 7.5 + 40, y / 7.5 + 40, 35, 3)
    reach = 24 + 11 * (around(a, 3.4, 33) - 0.5)
    lobes = 1.22 - (r / reach) ** 2.2 - 2.4 * np.clip(0.52 - lumps, 0, 1) - 0.55 * np.exp(-((r - 3) / 7) ** 2)
    bands(img, lobes, PLASMA)
    sparks(img, 12, 21, 25, 31, 6, [MAGENTA[2], ORANGE[2], GOLD[3]], 2)
    blast = img
    img, x, y, r, a = cell()
    lumps = noise(x / 6.5 + 70, y / 6.5 + 70, 37, 3)
    rags = 0.92 - np.abs(r - 21) / 10.5 - 2.6 * np.clip(0.55 - lumps, 0, 1)
    bands(img, rags * 0.72, PLASMA[:5])
    sparks(img, 9, 27, 22, 31, 4, [MAGENTA[2], ORANGE[2], GOLD[3]], 1)
    return [flash, blast, img]


def cross(img, x, y, arm, tone):
    """Croix de nanites épaisse de deux pixels, cœur blanc."""
    img[y - arm:y + arm + 2, x:x + 2] = img[y:y + 2, x - arm:x + arm + 2] = tone
    img[y - arm // 2:y + arm // 2 + 2, x:x + 2] = img[y:y + 2, x - arm // 2:x + arm // 2 + 2] = WHITE


def heal_frame(cy, rx, wake, motes, crosses, tones):
    """Anneau de nanites à la hauteur cy : moitié arrière sombre, filets de lumière sous l'avant, particules qui montent."""
    img, x, y, _, _ = cell()
    dy = y + MID - cy
    ring = np.abs(np.hypot(x / rx, dy / (rx * 0.27)) - 1) * rx * 0.55
    column = np.floor((x + MID) / 2).astype(int)
    drop = dy - rx * 0.27 * np.sqrt(np.clip(1 - (x / rx) ** 2, 0, 1))
    fall = drop / (wake * (0.25 + 0.75 * rnd(column, 0, int(cy))))
    thread = (np.abs(x) < rx) & (drop > 0) & (column % 2 == 0) & (rnd(column, 1, int(cy)) < 0.72)
    for reach, tone, alpha in ((1.0, tones[0], 130), (0.6, tones[1], 170), (0.25, tones[2], 230)):
        stamp(img, thread & (fall < reach), tone, alpha)
    stamp(img, (ring < 1.3) & (dy < 0), tones[0])
    stamp(img, (ring < 2.1) & (dy >= 0), tones[1])
    stamp(img, (ring < 1.2) & (dy >= 0), tones[2])
    stamp(img, (ring < 1.2) & (dy >= 0) & (np.abs(x + rx * 0.35) < rx * 0.35), WHITE)
    rng = random.Random(int(cy))
    for _ in range(motes):
        px, py = round(MID + rng.uniform(-rx, rx) * 0.95), round(cy + rng.uniform(-26, wake))
        if 1 < py < CELL - 7:
            img[py + 2:py + 2 + rng.randint(1, 5), px] = (*tones[0][:3], 200)
            img[py:py + 2, px:px + 2] = rng.choice(tones[1:])
    for px, py, arm in crosses:
        cross(img, px, py, arm, tones[1])
    return img


def heal_frames():
    """Nano-soin : l'anneau balaie le corps des pieds à la tête."""
    tones = [mix(CYAN[1], GREEN[1], 0.5), GREEN[2], GREEN[3], CYAN[3]]
    return [
        heal_frame(52, 22, 5, 10, ((17, 36, 3), (44, 28, 2)), tones),
        heal_frame(33, 27, 28, 18, ((13, 17, 3), (47, 11, 4), (31, 5, 2)), tones),
        heal_frame(12, 23, 30, 12, ((19, 30, 3), (43, 24, 2), (32, 46, 2)), [tones[0], tones[0], GREEN[2], GREEN[3]]),
    ]


def claw_frames():
    """Lacération numérique : trois entailles à cœur blanc, puis leurs lambeaux décalés ligne à ligne."""
    frames = []
    for late in (False, True):
        img, x, y, _, _ = cell()
        row = np.floor((y + MID) / 3).astype(int)
        tear = np.where(rnd(row, 1, 8) < (0.62 if late else 0.22), np.round((rnd(row, 2, 8) - 0.5) * (15 if late else 9)), 0)
        u, v = (x + tear - y) / math.sqrt(2), (x + tear + y) / math.sqrt(2)
        gash = np.zeros_like(x)
        for k, (offset, half) in enumerate(((-12, 27), (0, 33), (12, 27))):
            t = np.clip(np.abs(u - 2 * k + 2) / half, 0, 1)
            bow = v - offset - 5 * (1 - t ** 2) + 4
            gash = np.maximum(gash, 1 - np.abs(bow) / (np.maximum((2.6 if late else 5.2) * (1 - t ** 1.7), 0.01)))
        if late:
            gash = np.where(rnd(row, np.floor((x + MID) / 7).astype(int), 5) < 0.42, 0, gash)
        else:
            for shift, tone in ((-2, CYAN[2]), (2, MAGENTA[2])):  # franges d'un signal qu'on déchire
                stamp(img, (np.roll(gash, shift, 1) > 0.25) & (np.abs(x) < 29), tone)  # sans repasser par le bord opposé
        bands(img, gash, [RED[1], RED[2], RED[3]] if late else [RED[0], RED[1], RED[2], RED[2], WHITE, WHITE])
        rng = random.Random(6 + late)
        for _ in range(12 if late else 7):
            px, py, wide = rng.randint(4, 54), rng.randint(6, 56), rng.randint(2, 6)
            img[py:py + 1 + (wide > 3), px:px + wide] = rng.choice((RED[1], RED[2], RED[3]))
        frames.append(img)
    return frames


def bolt(d, x0, y0, x1, y1, rng, sway, tones):
    """Éclair brisé entre deux points : gaine colorée, âme claire."""
    points = [(x0 + (x1 - x0) * t + rng.uniform(-sway, sway) * (0 < t < 1), y0 + (y1 - y0) * t + rng.uniform(-sway, sway) * (0 < t < 1))
              for t in (0, 0.25, 0.5, 0.75, 1)]
    for width, tone in zip((3, 1), tones):
        d.line(points, fill=tone, width=width)


def emp_frames():
    """Onde IEM : l'anneau d'éclairs s'élargit puis se rompt."""
    frames = []
    for radius, arcs, spokes, seed in ((12, 9, 5, 3), (21, 14, 6, 5), (28, 18, 0, 8)):
        img, d = layer(CELL, CELL)
        rng = random.Random(seed)
        last = spokes == 0
        tones = (VIOLET[1], CYAN[2]) if last else (CYAN[1], CYAN[4])
        spots = [(radius + rng.uniform(-2.5, 2.5) - last, k * math.tau / arcs) for k in range(arcs)]
        spots = [(MID + r * math.cos(a), MID + r * math.sin(a)) for r, a in spots]
        for k, (x, y) in enumerate(spots):
            if not last or k % 3:
                bolt(d, x, y, *spots[(k + 1) % arcs], rng, 1.8, tones)
            if k % 2 and not last:
                bolt(d, x, y, MID + (x - MID) * 1.42, MID + (y - MID) * 1.42, rng, 2, (CYAN[1], CYAN[3]))
        for k in range(spokes):
            a = (k + rng.random() * 0.5) * math.tau / spokes
            bolt(d, MID, MID, MID + radius * math.cos(a), MID + radius * math.sin(a), rng, 2.6, (VIOLET[1], CYAN[3]))
        img = np.array(img)
        _, x, y, r, _ = cell()
        if not last:
            bands(img, 1.15 - r / (9 if radius < 15 else 6), [CYAN[2], CYAN[3], WHITE, WHITE])
        sparks(img, 5 + 3 * last, seed, radius, 30, 3, [CYAN[1], CYAN[3]], 2)
        frames.append(img)
    return frames


def virus_frames():
    """Virus : crâne de données violet aux franges de Rémanence, qui se défait en voxels montants."""
    frames = []
    for late in (False, True):
        img = np.zeros((CELL, CELL, 4), np.uint8)
        rng = random.Random(12)
        voxels = []
        for j, line in enumerate(SKULL):
            slide = rng.choice((-7, -4, 0, 0, 4, 6)) if late else {3: -6, 4: -6, 13: 5}.get(j, 0)
            for i, mark in enumerate(line):
                if mark != ".":
                    voxels.append((13 + i * 2 + slide, 14 + j * 2, mark, (i - 6) ** 2 + (j - 4) ** 2))
        for dx, tone in ((-2, CYAN[2]), (2, MAGENTA[2])):
            for px, py, _, _ in voxels:
                img[py:py + 2, px + dx:px + dx + 2] = tone
        for px, py, mark, far in voxels:
            gone = late and rng.random() < 0.42 - py * 0.004
            tone = {"o": WHITE, "x": INK}.get(mark, VIOLET[3] if far < 9 else VIOLET[2] if far < 85 else VIOLET[1])
            if gone:
                img[py:py + 2, px - 2:px + 4] = 0
                rise = rng.randint(4, 16)
                img[max(0, py - rise):max(0, py - rise) + 2, px:px + 2] = rng.choice((VIOLET[2], VIOLET[3], GOLD[3], CYAN[2]))
            else:
                img[py:py + 2, px:px + 2] = tone
        frames.append(img)
    return frames


def vfx_sheet():
    """Les seize images d'effet, dans l'ordre attendu par l'écran de combat."""
    frames = impact_frames() + plasma_frames() + heal_frames() + claw_frames() + emp_frames() + virus_frames()
    return strip([Image.fromarray(np.asarray(f)) for f in frames], CELL, CELL)


# ---------------------------------------------------------------- Fond : le souvenir (le phare de l'enfance)
# Repris au pixel près : c'est l'image d'avant la Rémanence, dans son ancien style, exprès.
SEA_LINE, CLIFF = 132, 158
DAWN = [(0.0, "#0e0b26"), (0.45, "#26184e"), (0.75, "#4c2766"), (0.92, "#8e3d6a"), (1.0, "#e07a4a")]
DAWN_CLOUDS = ((80, 102, 64), (215, 116, 84), (372, 96, 50), (300, 122, 40))
OUTCROPS = [
    ([(0, 176), (0, 146), (9, 139), (22, 142), (31, 151), (44, 156), (56, 166), (40, 172)], [(0, 146), (9, 139), (22, 142), (16, 148), (4, 150)]),
    ([(480, 178), (480, 144), (468, 138), (452, 141), (440, 150), (426, 155), (414, 166), (436, 174)],
     [(480, 144), (468, 138), (452, 141), (458, 147), (474, 149)]),
]


def dawn_sky(bg):
    """Ciel de l'indigo à l'ambre, étoiles."""
    px = bg.load()
    stops = [(t, rgba(c)) for t, c in DAWN]
    for y in range(SEA_LINE):
        t = y / (SEA_LINE - 1)
        i = next(i for i in range(len(stops) - 1) if stops[i][0] <= t <= stops[i + 1][0])
        base = lerp_color(stops[i][1], stops[i + 1][1], (t - stops[i][0]) / (stops[i + 1][0] - stops[i][0]))
        for x in range(BW):
            px[x, y] = lerp_color(base, stops[i + 1][1], 0.03 if (x + y) % 2 == 0 else 0.0)
    for i in range(70):
        n = hash2d(i, 1, 2026)
        x, y, a = n % BW, (n >> 9) % int(SEA_LINE * 0.62), 120 + (n >> 3) % 135
        put_px(bg, x, y, rgba("#fffbe6", a) if n % 3 else rgba("#bcd0ff", a))
        if n % 11 == 0:
            for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                put_px(bg, x + ox, y + oy, rgba("#d8e4ff", 90))


def dawn_cloud(bg, cx, cy, rw):
    """Nappe de nuage ourlée d'ambre par-dessous."""
    cloud = Image.new("RGBA", bg.size, CLEAR)
    for k in range(7):
        fill_ellipse(cloud, cx + (k - 3) * rw * 0.26, cy - (2 if k % 3 == 1 else 0), rw * 0.24 + (k % 2) * 4, 3.6 + (k % 3), rgba("#2e1d4e"))
    px = cloud.load()
    for y in range(cy - 10, cy + 8):
        for x in range(max(0, cx - rw - 10), min(BW, cx + rw + 10)):
            if not px[x, y][3]:
                continue
            if not px[x, y + 1][3]:
                px[x, y] = rgba("#f0a060")
                if px[x, y - 1][3]:
                    px[x, y - 1] = rgba("#9a4a6a")
            elif not px[x, y - 1][3]:
                px[x, y] = rgba("#3e2a62")
    bg.alpha_composite(cloud)


def wander(x, y, angle, steps, length, squash, turn, seed, salt, limit=None):
    """Ligne brisée au hasard reproductible."""
    points = [(x, y)]
    for j in range(steps):
        angle += math.radians(hash2d(seed, j, salt) % (2 * turn + 1) - turn)
        if limit:
            angle = max(-math.pi + limit, min(-limit, angle))
        points.append((points[-1][0] + math.cos(angle) * length, points[-1][1] + math.sin(angle) * squash))
    return points


def strokes(bg, lines, color, width=1):
    for points in lines:
        for (xa, ya), (xb, yb) in zip(points, points[1:]):
            draw_line_px(bg, int(xa), int(ya), int(xb), int(yb), color, width)


def dawn_horizon(bg):
    """Lueur de l'aube et horizon qui se fend, avec ses ramifications."""
    px = bg.load()
    for y in range(SEA_LINE - 26, SEA_LINE):
        t = (y - (SEA_LINE - 26)) / 26
        for x in range(BW):
            px[x, y] = lerp_color(px[x, y], rgba("#ffb45a"), math.exp(-((x - 236) / 170) ** 2) * t * t * 0.55)
    for x in range(BW):
        put_px(bg, x, SEA_LINE - 1, rgba("#ffc25a"))
        put_px(bg, x, SEA_LINE - 2, rgba("#ff9a4a", 160))
    cracks = []
    for k, (x0, n) in enumerate(((168, 3), (236, 5), (252, 3), (318, 3))):
        main = wander(x0, SEA_LINE - 2, -math.pi / 2 + (k - 1.5) * 0.2, n, 4, 4, 40, k, 51, 0.35)
        cracks += [main, wander(*main[2], -math.pi / 2 + (0.7 if k % 2 else -0.7), 2, 3, 3, 40, k + 10, 51, 0.35)]
    strokes(bg, cracks, rgba("#ff8a4a", 70), 3)
    strokes(bg, cracks, rgba("#ffe39a"))


def headland(bg):
    """Promontoire et phare éteint, en silhouette."""
    dark, rim = rgba("#151026"), rgba("#5a3a5e")
    for x in range(360, BW):
        top = SEA_LINE - int(10 + 14 * math.sin((x - 360) / 120.0 * math.pi * 0.8) + (hash2d(x // 3, 0, 9) % 3))
        fill_rect(bg, x, top, 1, SEA_LINE - top, rgba("#1a1330"))
        put_px(bg, x, top, rgba("#4a2f55"))
    lx, foot = 426, SEA_LINE - 22
    for y in range(foot - 56, foot):
        half = int(round(5 + (y - (foot - 56)) / 56.0 * 3))
        fill_rect(bg, lx - half, y, 2 * half + 1, 1, dark)
        put_px(bg, lx - half, y, rim)
    fill_rect(bg, lx - 8, foot - 58, 17, 2, dark)
    fill_rect(bg, lx - 5, foot - 66, 11, 8, dark)
    for x in range(lx - 4, lx + 5, 3):
        fill_rect(bg, x, foot - 65, 2, 6, rgba("#2a2140"))
    fill_ellipse(bg, lx, foot - 68, 6, 3, dark)
    put_px(bg, lx, foot - 72, dark)
    put_px(bg, lx - 5, foot - 66, rim)


def golden_sea(bg):
    """Mer sombre aux reflets d'aube."""
    px = bg.load()
    for y in range(SEA_LINE, CLIFF + 8):
        t = (y - SEA_LINE) / float(CLIFF + 8 - SEA_LINE)
        base = lerp_color(rgba("#241a46"), rgba("#141030"), t)
        for x in range(BW):
            wave = math.sin(x * 0.09 + y * 0.8) + math.sin(x * 0.031 - y * 0.5)
            c = lerp_color(base, rgba("#3a2d66"), 0.6) if wave > 1.5 else base
            glint = math.exp(-((x - 236) / (60.0 + t * 90)) ** 2)
            if hash2d(x // 3, y, 77) % 9 == 0 and glint > 0.15 and (y - SEA_LINE) % 3 != 2:
                c = lerp_color(c, rgba("#ffc25a"), min(1.0, glint * 1.2))
            px[x, y] = c


def cliff_top(bg):
    """Plateau rocheux, strates éclairées par le haut."""
    px = bg.load()
    for y in range(CLIFF - 6, BH):
        base = lerp_color(rgba("#3d3550"), rgba("#221d30"), max(0.0, (y - CLIFF) / float(BH - CLIFF)))
        for x in range(BW):
            edge = CLIFF + int(3 * math.sin(x * 0.05) + 2 * math.sin(x * 0.13 + 1.0)) + (hash2d(x // 4, 0, 3) % 3)
            if y < edge:
                continue
            n, c = hash2d(x, y, 512), base
            if y <= edge + 1:
                c = rgba("#7a5a78") if y == edge else rgba("#5a4566")
            elif n % 17 == 0:
                c = lerp_color(base, rgba("#6a6084"), 0.35)
            elif n % 13 == 0:
                c = lerp_color(base, rgba("#120e1c"), 0.3)
            px[x, y] = c
    for i in range(18):
        n = hash2d(i, 9, 31)
        x0, y0 = n % BW, CLIFF + 14 + (n >> 9) % (BH - CLIFF - 18)
        for x in range(x0, min(BW, x0 + 18 + (n >> 4) % 30)):
            y = y0 + int(round(math.sin((x - x0) * 0.15) * 1.2))
            put_px(bg, x, y, rgba("#151120"))
            put_px(bg, x, y - 1, rgba("#4a4262"))


def cliff_dressing(bg):
    """Rochers en coulisses, fissures d'aube dans le sol, herbe rase."""
    for body, top in OUTCROPS:
        poly(bg, body, rgba("#221c31"))
        poly(bg, top, rgba("#4a3f60"))
        strokes(bg, [top[:3]], rgba("#7a6488"))
        way = 1 if body[0][0] == 0 else -1
        for k in range(3):
            x0 = body[2][0] + (hash2d(k, len(body), 9) % 20) * way
            draw_line_px(bg, x0, 152 + k * 5, x0 + 6 * way, 156 + k * 5, rgba("#151120"))
    for k, (x0, y0) in enumerate(((60, 236), (402, 222), (150, 252), (330, 258))):
        points = wander(x0, y0, 0.0 if k % 2 == 0 else math.pi, 5, 5, 2, 30, k, 61)
        for step in zip(points, points[1:]):
            strokes(bg, [step], rgba("#ff9a4a", 90), 3)
            strokes(bg, [step], rgba("#ffcf6a"))
    for x in range(8, BW - 8, 13):
        gy = CLIFF + 8 + (hash2d(x, 88, 33) % 14)
        for dx in (-2, 0, 2):
            draw_line_px(bg, x + dx, gy + 4, x + dx + 2, gy, rgba("#2e4a4a"))
        put_px(bg, x + 2, gy, rgba("#5a7a6a"))


def arena_slab(bg):
    """Dalle de pierre usée où se tiennent les combattants."""
    fill_ellipse(bg, 240, 184, 198, 22, rgba("#1f1a2c"))
    fill_ellipse(bg, 240, 183, 184, 17, rgba("#4a4262"))
    fill_ellipse(bg, 240, 182, 168, 12, rgba("#554c70"))
    for i in range(14):
        n = hash2d(i, 41, 7)
        x0, y0 = 90 + n % 300, 172 + (n >> 8) % 20
        if ((x0 - 240) / 180.0) ** 2 + ((y0 - 183) / 15.0) ** 2 < 0.85:
            draw_line_px(bg, x0, y0, x0 + ((n >> 3) % 2 * 2 - 1) * (6 + (n >> 5) % 10), y0 + 3 + (n >> 11) % 4, rgba("#2e2840"))
    for i in range(40):
        n = hash2d(i, 77, 19)
        x, y = 76 + (n % 328), 170 + ((n >> 4) % 26)
        if ((x - 240) / 184.0) ** 2 + ((y - 183) / 17.0) ** 2 < 0.9:
            put_px(bg, x, y, rgba("#3c3552"))
            put_px(bg, x + 1, y, rgba("#6f6590"))
    for x in range(58, 423):
        y = 183 - int(17 * math.sqrt(max(0.0, 1 - ((x - 240) / 184.0) ** 2)))
        put_px(bg, x, y, lerp_color(rgba("#8a6a80"), rgba("#e0a070"), math.exp(-((x - 236) / 120.0) ** 2)))


def souvenir_background():
    """La falaise du phare, telle que Kael s'en souvient."""
    bg = Image.new("RGBA", (BW, BH), INK)
    dawn_sky(bg)
    for cloud in DAWN_CLOUDS:
        dawn_cloud(bg, *cloud)
    for paint in (dawn_horizon, headland, golden_sea, cliff_top, cliff_dressing, arena_slab):
        paint(bg)
    return bg


# ----------------------------------------------------------------

def build_all(root):
    """Écrit les fonds de combat, les effets visuels et les deux plans de l'écran titre."""
    title = title_background()
    images = {
        "battle_bg_quai": quai_background(),
        "battle_bg_neons": neons_background(),
        "battle_bg_metro": metro_background(),
        "battle_bg_hopital": hopital_background(),
        "battle_bg_nef": nef_background(),
        "battle_bg_tour": tour_background(),
        "battle_bg_souvenir": souvenir_background(),
        "vfx_sheet": vfx_sheet(),
        "title_bg": title,
        "title_fg": title_foreground(title),
    }
    for name, img in images.items():
        img.save(os.path.join(root, "assets", name + ".png"))


if __name__ == "__main__":
    build_all(os.path.dirname(HERE))
