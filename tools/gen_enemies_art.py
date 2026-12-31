"""Ennemis ordinaires : douze bandes de 4 images 80×80 (repos, repos, attaque, touché), tournés vers la droite."""

import math
import os

import numpy as np
from PIL import Image, ImageDraw

from art_common import (
    CYAN, GOLD, GREEN, INK, MAGENTA, NIGHT, ORANGE, RED, RUST, STEEL, VIOLET, WHITE,
    add_outline, draw_line_px, glow_on_empty, hash2d, lerp_color, put_px, ramp, strip,
)

S = 80
KEY = (-0.50, -0.64, 0.58)  # direction de la lumière principale, en haut à gauche
YY, XX = np.mgrid[0:S, 0:S] + 0.5


# ---------------------------------------------------------------- Volumes éclairés

def _blank():
    """Image vide."""
    return Image.new("RGBA", (S, S), (0, 0, 0, 0))


def _grow(mask):
    """Masque dilaté d'un pixel."""
    p = np.pad(mask, 1)
    return p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]


def _lay(img, mask, normal, tones, line=INK, lift=0.0, neon=None, clip=True):
    """Pose un volume : tons francs selon la normale, reflet de néon à contre-jour, trait d'encre sur ce qu'il recouvre."""
    mask = mask & clip
    lum = sum(n * k for n, k in zip(normal, KEY)) + lift
    idx = np.clip((lum + 0.33) / 1.55 * len(tones), 0, len(tones) - 1).astype(int)
    px = np.zeros((S, S, 4), np.uint8)
    px[mask] = np.array(tones, np.uint8)[idx[mask]]
    if neon:
        px[mask & _grow(~mask) & (normal[0] > 0.45)] = neon
    if line:
        px[_grow(mask) & ~mask & (np.asarray(img.getchannel("A")) > 120)] = line
    img.alpha_composite(Image.fromarray(px))


def ball(img, cx, cy, rx, ry, tones, deg=0.0, **k):
    """Ellipsoïde plein."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    u, v = ((XX - cx) * c + (YY - cy) * s) / rx, ((YY - cy) * c - (XX - cx) * s) / ry
    d2 = u * u + v * v
    _lay(img, d2 <= 1.0, (u * c - v * s, u * s + v * c, np.sqrt(np.clip(1.0 - d2, 0, 1))), tones, **k)


def spline(pts, closed=False, step=8):
    """Courbe lisse (Catmull-Rom) passant par les points."""
    p = [np.array(q, float) for q in pts]
    n = len(p)
    out = []
    for i in range(n if closed else n - 1):
        a, b, c, d = (p[(i + j) % n] if closed else p[min(max(i + j, 0), n - 1)] for j in (-1, 0, 1, 2))
        for t in (j / step for j in range(step)):
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out if closed else out + [p[-1]]


def tube(img, pts, r0, r1, tones, smooth=True, **k):
    """Tuyau, membre ou câble de rayon r0 à r1 le long d'une courbe."""
    path = np.array(spline(pts) if smooth else pts, float)
    seg = np.concatenate([np.linspace(a, b, 2 + int(math.dist(a, b) * 2))[:-1] for a, b in zip(path, path[1:])] + [path[-1:]])
    r = np.linspace(r0, r1, len(seg))
    dx, dy = XX[..., None] - seg[:, 0], YY[..., None] - seg[:, 1]
    near = np.argmin(np.hypot(dx, dy) - r, axis=2)[..., None]
    u = np.take_along_axis(dx, near, 2)[..., 0] / r[near[..., 0]]
    v = np.take_along_axis(dy, near, 2)[..., 0] / r[near[..., 0]]
    d2 = u * u + v * v
    _lay(img, d2 <= 1.0, (u, v, np.sqrt(np.clip(1.0 - d2, 0, 1))), tones, **k)


def _polygon(pts):
    """Masque d'un polygone, bords nets."""
    big = Image.new("L", (S * 4, S * 4))
    ImageDraw.Draw(big).polygon([(x * 4, y * 4) for x, y in pts], fill=255)
    return np.asarray(big.resize((S, S), Image.BOX)) >= 128


def _depth(mask):
    """Distance de chaque pixel du masque au bord de la forme."""
    p = np.pad(mask, 1)
    edge, inside = np.argwhere(_grow(p) & ~p), np.argwhere(p)
    out = np.zeros(p.shape)
    out[p] = np.sqrt(((inside[:, None] - edge[None]) ** 2).sum(2)).min(1) - 0.5
    return out[1:-1, 1:-1]


def plate(img, pts, tones, bevel=2.5, dome=0.35, smooth=False, **k):
    """Forme libre bombée : arête arrondie sur « bevel » pixels et courbure d'ensemble « dome »."""
    mask = _polygon(spline(pts, True) if smooth else pts)
    if not mask.any():
        return
    t = 1.0 - np.clip(_depth(mask) / bevel, 0, 1)
    h = np.pad(bevel * np.sqrt(1.0 - t * t), 1, mode="edge")
    h = sum(np.roll(h, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)) / 9.0
    gy, gx = np.gradient(h)
    ys, xs = np.nonzero(mask)
    nx = -gx[1:-1, 1:-1] + dome * (XX - xs.mean() - 0.5) / max(1.0, np.ptp(xs) / 2)
    ny = -gy[1:-1, 1:-1] + dome * (YY - ys.mean() - 0.5) / max(1.0, np.ptp(ys) / 2)
    n = np.sqrt(nx * nx + ny * ny + 1.0)
    _lay(img, mask, (nx / n, ny / n, 1.0 / n), tones, **k)


def ellipse(cx, cy, rx, ry, deg=0.0, start=0.0, end=360.0):
    """Points d'un arc d'ellipse : anneaux et cercles à passer à « tube »."""
    P = at(cx, cy, deg)
    n = max(6, int(abs(end - start) / 12))
    turns = [math.radians(start + (end - start) * i / n) for i in range(n + 1)]
    return [P(math.cos(a) * rx, math.sin(a) * ry) for a in turns]


def at(ox, oy, deg=0.0, k=1.0):
    """Repère local tourné de « deg » (sens horaire) autour de (ox, oy)."""
    c, s = math.cos(math.radians(deg)) * k, math.sin(math.radians(deg)) * k
    return lambda x, y: (ox + x * c - y * s, oy + x * s + y * c)


def dots(img, col, *points):
    """Pixels isolés."""
    for x, y in points:
        put_px(img, int(x), int(y), col)


def line(img, col, *points):
    """Ligne brisée d'un pixel."""
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        draw_line_px(img, int(x0), int(y0), int(x1), int(y1), col)


def dim(tones, k=0.45):
    """Même matière à l'ombre : tons tirés vers l'indigo."""
    return [lerp_color(c, NIGHT[0], k) for c in tones]


def halos(img, *glows):
    """Halos (x, y, rayon, couleur, force) sur le vide, éteints avant le bord qui les trancherait net."""
    empty = np.asarray(img)[..., 3] == 0
    for x, y, r, col, a in glows:
        glow_on_empty(img, x, y, r, r, col, a)
    px = np.asarray(img).copy()
    fade = (np.minimum.reduce([XX, YY, S - XX, S - YY]) / 10).clip(max=1)
    px[empty, 3] = (px[empty, 3] * fade[empty]).astype(np.uint8)
    return Image.fromarray(px)


def finish(img, glows=()):
    """Contour d'encre puis halos."""
    return halos(add_outline(img, INK), *glows)


# ---------------------------------------------------------------- Matières et effets

def _strands(seed):
    """Mèches de pelage : petites touches obliques qui cassent les paliers de ton."""
    across, along = ((XX + 1.7 * YY) // 3).astype(int), XX - 0.6 * YY
    row = np.vectorize(lambda i: hash2d(int(i), 7, seed) % 9)(across)
    cell = np.vectorize(lambda i, j: hash2d(int(i), int(j), seed) % 100)(across, (along + row) // 7)
    return (cell / 100.0 - 0.5) * 0.3


def tufts(img, dx, dy, *points):
    """Touffes effilées vers (dx, dy), de la couleur du pelage à leur racine."""
    n = math.hypot(dx, dy) or 1.0
    for x, y in points:
        px, py = -dy / n * 2, dx / n * 2
        col = img.getpixel((int(np.clip(x, 0, S - 1)), int(np.clip(y, 0, S - 1))))
        ImageDraw.Draw(img).polygon([(x + px, y + py), (x - px, y - py), (x + dx, y + dy)], fill=col)


def bolt(img, p0, p1, tones, seed=0, jag=3.0):
    """Arc électrique en zigzag : gaine colorée, cœur blanc."""
    (x0, y0), (dx, dy) = p0, (p1[0] - p0[0], p1[1] - p0[1])
    n = max(3, int(math.hypot(dx, dy) / 5))
    pts = []
    for i in range(n + 1):
        off = (-1) ** i * jag * (0.45 + (hash2d(i, 1, seed) % 5) / 7) * (0 < i < n) / math.hypot(dx, dy)
        pts.append((x0 + dx * i / n - dy * off, y0 + dy * i / n + dx * off))
    for ox, oy in ((1, 0), (0, 1), (-1, 0)):
        line(img, tones[2], *[(x + ox, y + oy) for x, y in pts])
    line(img, WHITE, *pts)


def veil(img, pixels):
    """Pixels translucides (x, y, couleur, force) : « put_px » les noircirait au-dessus du vide."""
    px = np.zeros((S, S, 4), np.uint8)
    for x, y, col, k in pixels:
        if 0 <= x < S and 0 <= y < S:
            px[int(y), int(x)] = (*col[:3], int(255 * min(1, k)))
    img.alpha_composite(Image.fromarray(px))


def flare(img, x, y, r, tones):
    """Éclat en croix sur un œil qui vise : signe commun de l'attaque imminente."""
    for dx, dy, reach in ((1, 0, r), (-1, 0, r), (0, 1, int(r * 0.55)), (0, -1, int(r * 0.55))):
        fades = [1 - i / reach for i in range(reach)]
        veil(img, [(x + dx * i, y + dy * i, WHITE if k > 0.7 else tones[-1], k * 1.3) for i, k in enumerate(fades)])


def burst(img, x, y, r, tones, seed=0):
    """Étoile de choc : pointes inégales, cœur blanc."""
    for k, tone in ((1.0, tones[2]), (0.68, tones[-1]), (0.4, WHITE)):
        pts = []
        for i in range(16):
            reach = r * k * ((0.62 + 0.38 * (hash2d(i, 3, seed) % 5) / 4) if i % 2 == 0 else 0.34)
            pts.append((x + math.cos(math.tau * i / 16) * reach, y + math.sin(math.tau * i / 16) * reach))
        px = np.zeros((S, S, 4), np.uint8)
        px[_polygon(pts)] = tone
        img.alpha_composite(Image.fromarray(px))


def debris(img, x, y, n, spread, cols, seed=0):
    """Éclats projetés autour d'un choc."""
    for i in range(n):
        h = hash2d(i, 11, seed)
        a, d = (h % 360) * math.tau / 360, spread * (0.55 + (h >> 9) % 46 / 100)
        dots(img, cols[i % len(cols)], (x + math.cos(a) * d, y + math.sin(a) * d))


def paper(s, half, *path):
    """Bande de papier imprimé qui ondule le long d'une courbe, bout arraché."""
    p = np.array(spline(path, step=5))
    way = np.gradient(p, axis=0)
    n = way[:, ::-1] * (-1, 1) / np.linalg.norm(way, axis=1)[:, None]
    for i in range(len(p) - 1):
        quad = [p[i] + n[i] * half, p[i + 1] + n[i + 1] * half, p[i + 1] - n[i + 1] * half, p[i] - n[i] * half]
        lit = abs(n[i] @ KEY[:2])
        plate(s, quad, [WHITE if lit > 0.4 else (STEEL[5] if lit > 0.2 else STEEL[4])], line=None)
    for u in (-0.75, 0, 0.75):
        plate(s, [p[-1] + n[-1] * half * (u - 0.3), p[-1] + n[-1] * half * u + way[-1] * 1.6, p[-1] + n[-1] * half * (u + 0.3)], [STEEL[5]], line=None)
    for i in range(2, len(p) - 1, 2):
        h = hash2d(i, 6)
        dots(s, STEEL[2], *[p[i] + n[i] * u for u in np.arange(1.6 - half, half - 1.2 - h % 4) if (int(u * 2) + h) % 5])


FONT = {c: g.split("/") for c, g in {
    "O": "###/#.#/#.#/#.#/###", "F": "###/#../##./#../#..", "R": "##./#.#/##./#.#/#.#", "E": "###/#../##./#../###",
    "!": "#/#/#/./#", "-": ".../.../###/.../...", "5": "###/#../##./..#/##.", "0": "###/#.#/#.#/#.#/###",
    "%": "#.#/..#/.#./#../#.#", "4": "#.#/#.#/###/..#/..#", "S": ".##/#../.#./..#/##.", "A": ".#./#.#/###/#.#/#.#",
    "I": "#/#/#/#/#", "1": "##./.#./.#./.#./###", " ": "././././.",
}.items()}


def text(img, x, y, word, col, tall=1):
    """Texte en lettres de 3×5 pixels, étirées en hauteur si « tall » vaut 2."""
    for ch in word:
        for j in range(5 * tall):
            dots(img, col, *[(x + i, y + j) for i, bit in enumerate(FONT[ch][j // tall]) if bit == "#"])
        x += len(FONT[ch][0]) + 1


def _shift(px, dx):
    """Décalage horizontal sans repli d'un bord à l'autre."""
    out = np.zeros_like(px)
    if dx >= 0:
        out[:, dx:] = px[:, :px.shape[1] - dx]
    else:
        out[:, :dx] = px[:, -dx:]
    return out


def fringes(img, dx=1, a=170):
    """Aberration chromatique : copie cyan à gauche, magenta à droite, visibles autour du dessin seulement."""
    solid = np.asarray(img)[..., 3] > 120
    px = np.zeros((S, S, 4), np.uint8)
    px[_shift(solid, dx)] = (*MAGENTA[2][:3], a)
    px[_shift(solid, -dx)] = (*CYAN[2][:3], a)
    out = Image.fromarray(px)
    out.alpha_composite(img)
    return out


def scanlines(img, k=0.18, a=225):
    """Trame d'hologramme : une ligne sur deux assombrie vers le magenta et légèrement transparente."""
    px = np.asarray(img).copy()
    px[1::2, :, :3] = (px[1::2, :, :3] * (1 - k * np.array((0.55, 1.2, 0.4)))).astype(np.uint8)
    px[1::2, :, 3] = np.minimum(px[1::2, :, 3], a)
    return Image.fromarray(px)


def slices(img, seed, reach=7, bands=6):
    """Déchirure d'image : bandes décalées tantôt à gauche, tantôt à droite, frangées de cyan et de magenta."""
    px = np.asarray(img)
    out = np.zeros_like(px)
    y, way = 0, 1
    while y < S:
        h = hash2d(y, 5, seed)
        size = 2 + h % (S // bands)
        shift = way * (2 + (h >> 8) % (reach - 1)) if (h >> 4) % 3 else 0
        out[y:y + size] = _shift(px[y:y + size], shift)
        y, way = y + size, -way
    return fringes(Image.fromarray(out), 2)


def spectral(img, tones, top=0, fade=(62, 80), a=210):
    """Rémanence : le dessin devient lumière translucide, arêtes vives, et se dissout vers le bas."""
    px = np.asarray(img)
    solid = px[..., 3] > 120
    lum = px[..., :3].max(2) / 255.0
    lum = np.where(_depth(solid) < 1.2, np.maximum(lum * 0.8, 0.72), lum * 0.8)
    out = np.zeros_like(px)
    out[solid] = np.array(tones, np.uint8)[np.clip(lum[solid] * len(tones), 0, len(tones) - 1).astype(int)]
    gone = np.clip((YY - fade[0]) / (fade[1] - fade[0]), 0, 1) + np.clip((top - YY) / max(top, 1), 0, 1)
    grain = np.vectorize(lambda x, y: hash2d(int(x) // 3, int(y), 21) % 100 / 100)(XX, YY)
    out[..., 3] = np.where(solid & (grain >= gone ** 1.7), np.minimum(255, a + 45 * (lum > 0.7)) * (1 - 0.5 * gone), 0)
    return Image.fromarray(out)


def dust(img, seed, n=8, tones=(GOLD[2], GOLD[3], GOLD[4])):
    """Poussière d'or de la Rémanence, posée sur le vide."""
    for i in range(n):
        h = hash2d(i, 17, seed)
        x, y = 4 + h % 72, 6 + (h >> 8) % 62
        if img.getpixel((x, y))[3] == 0:
            put_px(img, x, y, tones[i % len(tones)])


# ---------------------------------------------------------------- Rat de soute

FUR = ramp("#1d1a38 #352d52 #554870 #7d6c8e #b3a0b2")
PINK = ramp("#6b3459 #b5667e #f0a9a4")
IVORY = ramp("#a8652a #f0c48a #fff3cf")
METAL = [NIGHT[1]] + STEEL
HAIR = _strands(3)

# corps (dx, dy, angle), tête (dx, dy, angle), mâchoire, pieds (avant proche, avant lointain, arrière proche, arrière
# lointain), queue, angle de la prise, œil
RAT = [
    ((0, 0, 0), (0, 0, 0), 8, ((45, 75), (52, 75), (15, 75), (26, 75)),
     [(11, 62), (4, 55), (4.4, 43), (11, 33), (11, 22), (17, 14)], -12, 1.0),
    ((0, 1, 2), (0, 2, 4), 4, ((45, 75), (52, 75), (15, 75), (26, 75)),
     [(11, 63), (5, 57), (3.6, 46), (9, 36), (11, 25), (16, 16)], 10, 0.6),
    ((5, -9, -16), (1, -2, -12), 46, ((58, 66), (66, 57), (5, 74), (14, 75)),
     [(14, 52), (5, 44), (4, 26), (14, 11), (30, 5), (46, 7)], 24, 1.5),
    ((2, 1, -14), (-3, -2, -28), 26, ((43, 66), (53, 62), (16, 75), (28, 75)),
     [(12, 62), (4, 57), (4, 44), (10, 33), (6, 23), (10, 15)], -60, 0.0),
]


def _rat_tail(s, path, deg):
    """Queue-câble terminée par une prise USB."""
    tube(s, path, 1.6, 1.6, MAGENTA[:4])
    T = at(*path[-1], deg)
    plate(s, [T(*q) for q in [(-1, -3), (6, -3), (7, -2), (7, 2), (6, 3), (-1, 3)]], NIGHT, bevel=1.5)
    plate(s, [T(*q) for q in [(7, -2.5), (13, -2.5), (13, 2.5), (7, 2.5)]], STEEL[1:], bevel=1.2)
    dots(s, INK, T(9, -1), T(11, -1))
    return T(14, 0)


def _rat_leg(s, hip, knee, foot, tones, neon=None):
    """Patte : cuisse, tibia, pied rose à trois doigts griffus."""
    tube(s, [hip, knee, foot], 4.5, 2, tones, neon=neon)
    x, y = foot
    plate(s, [(x - 3, y - 2), (x + 2, y - 3), (x + 7, y - 1), (x + 8, y + 2.6), (x - 3, y + 2.6)], PINK, bevel=2.4)
    for i in (2, 5):
        line(s, PINK[0], (x + i, y), (x + i, y + 2))
    dots(s, IVORY[2], (x + 3, y + 2), (x + 6, y + 2), (x + 8, y + 1))


def _rat_back(s, B, led):
    """Échine greffée : plaque d'acier, ailettes de refroidissement et bande de LED."""
    for x, y, h in ((12, 42, 8), (18, 37, 10), (25, 34, 10), (32, 33, 7)):
        plate(s, [B(x - 2, y + 4), B(x - 6, y - h + 2), B(x - 3, y - h), B(x + 3, y + 3)], METAL[1:], bevel=1.6)
    plate(s, [B(*q) for q in [(8, 48), (14, 38), (25, 32), (36, 32), (38, 37), (26, 39), (16, 45), (11, 53)]], METAL, bevel=3, smooth=True)
    for x, y in ((14, 44), (19, 40), (25, 37), (31, 36)):
        dots(s, led, B(x, y), B(x + 1, y))


def _rat_head(s, H, jaw, power):
    """Tête : oreilles, mâchoire d'acier, incisives et œil-caméra."""
    ball(s, *H(4, -13), 5, 6, dim(FUR), 10)
    J = at(*H(4, 6), jaw)
    if jaw > 15:
        plate(s, [H(3, 3), H(22, 6), J(16, 0), J(2, 3)], [INK, RED[0], RED[0], RED[1]], bevel=3)
    plate(s, [J(*q) for q in [(-6, -2), (4, 1), (15, 0), (17, 2), (15, 5), (5, 8), (-3, 7), (-7, 2)]], METAL, bevel=2.5)
    for x in (11.5, 14.5):
        plate(s, [J(x, 1), J(x + 2.4, 1), J(x + 2.2, -5), J(x + 0.8, -5)], IVORY, bevel=1)
    plate(s, [H(*q) for q in [(18, 6), (22.5, 6), (22, 15), (19.5, 15)]], IVORY, bevel=1.4)
    plate(s, [H(*q) for q in [(-10, -3), (-6, -10), (2, -12), (10, -9), (17, -3), (23, 0), (25, 4), (21, 8), (13, 8), (5, 9), (-4, 9), (-10, 4)]],
          FUR, bevel=9, smooth=True, lift=HAIR, neon=MAGENTA[1])
    tufts(s, -5, 4, H(-7, 5), H(-3, 8), H(-8, 1))
    ball(s, *H(24, 2), 2.5, 2.3, PINK)
    ball(s, *H(-4, -11), 6.5, 7.5, FUR, -15)
    ball(s, *H(-3, -10), 4, 5, PINK, -15, line=None)
    ball(s, *H(8, -2), 5, 4.6, METAL)
    ball(s, *H(8.5, -2), 3, 3, [INK, INK, RED[0]], line=None)
    if power:
        ball(s, *H(9, -1.4), 2.2, 2.2, [RED[1], RED[2]], line=None)
        dots(s, WHITE, H(8.4, -2))
    plate(s, [H(1, -8.4), H(7, -8.4), H(13.4, -4.6), H(12, -2.6), H(7, -4.8), H(1, -4.8)], METAL, bevel=1.6)


def _bent(hip, foot, out):
    """Genou d'une patte pliée de « out » pixels vers l'avant."""
    return ((hip[0] + foot[0]) / 2 + out, (hip[1] + foot[1]) / 2)


def _rat(f):
    """Rat de soute : dos voûté au repos, bond gueule ouverte, dard USB par-dessus la tête."""
    (bx, by, turn), (hx, hy, tilt), jaw, feet, tail, plug, power = RAT[f]
    s = _blank()
    pivot = at(20 + bx, 64 + by, turn)
    B = lambda x, y: pivot(x - 20, y - 64)
    nx, ny = B(46, 49)
    H = at(nx + hx, ny + hy, tilt)
    tip = _rat_tail(s, tail, plug)
    for hip, foot, out in ((B(26, 60), feet[3], 3), (B(45, 56), feet[1], 3)):
        _rat_leg(s, hip, _bent(hip, foot, out), foot, dim(FUR))
    body = [(9, 60), (8, 50), (14, 39), (25, 33), (38, 34), (48, 40), (53, 50), (50, 60), (41, 67), (26, 69), (15, 68)]
    plate(s, [B(*q) for q in body], FUR, bevel=14, smooth=True, lift=HAIR, neon=MAGENTA[1])
    tufts(s, -3, 6, B(48, 60), B(43, 64), B(37, 66))
    _rat_back(s, B, CYAN[3] if f < 3 else RED[2])
    ball(s, *B(20, 59), 11, 11, FUR, lift=HAIR)
    tufts(s, -6, 2, B(12, 58), B(12, 64))
    _rat_leg(s, B(18, 64), _bent(B(18, 64), feet[2], -4), feet[2], METAL)
    _rat_leg(s, B(42, 57), _bent(B(42, 57), feet[0], -1), feet[0], FUR, MAGENTA[1])
    _rat_head(s, H, jaw, power)
    ex, ey = H(9, -2)
    glows = [(ex, ey, 9, RED[2], 110 * power)]
    if f == 2:
        bolt(s, tip, (76, 6), CYAN, 9)
        bolt(s, tip, (76, 22), CYAN, 6)
        glows.append((*tip, 13, CYAN[2], 150))
    if f == 3:
        burst(s, 66, 49, 12, GOLD, 2)
        debris(s, 60, 44, 9, 18, [GOLD[3], CYAN[3], WHITE], 5)
    out = finish(s, glows)
    for root, end in (((25, -1), (30, -5)), ((27, 3), (31, 3)), ((24, 7), (30, 11))):
        line(out, FUR[4], H(*root), H(*end))
    return out


# ---------------------------------------------------------------- Drone récupérateur

ENAMEL = [STEEL[1], STEEL[2], STEEL[3], STEEL[4], STEEL[5], WHITE]
BLACK = [INK, NIGHT[0], NIGHT[1], NIGHT[2], NIGHT[3]]

# coque (x, y, angle), bras avant (coude, poignet, angle, ouverture, taille), bras arrière (coude, poignet),
# doudou (dx, dy, angle), déphasage des pales, œil
DRONE = [
    ((38, 31, 0), (18, 17, 21, 24, 66, 34, 1.0), (-15, 15, -14, 18), (0, 0, 5), 0, 1.0),
    ((38, 32, 2), (19, 16, 23, 23, 56, 20, 1.0), (-15, 15, -15, 18), (0, 0, -7), 1, 0.7),
    ((34, 32, 17), (24, 9, 27, 7, 8, 48, 1.45), (-14, 15, -14, 19), (0, 0, 22), 2, 1.5),
    ((39, 34, -20), (14, 18, 14, 25, 110, 58, 1.0), (-14, 14, -17, 18), (9, 6, -74), 3, 0.35),
]


def helia(img, x, y, r, sun=GOLD[2], ray=GOLD[3]):
    """Logo HELIA : demi-soleil à rayons posé sur une ligne."""
    for j in range(r):
        half = int(math.sqrt(r * r - j * j) + 0.4)
        line(img, sun, (x - half + 1, y - 1 - j), (x + half - 1, y - 1 - j))
    line(img, ray, (x - r - 1, y + 1), (x + r + 1, y + 1))
    dots(img, ray, (x, y - r - 2), (x - r, y - r), (x + r, y - r), (x - r - 2, y - 2), (x + r + 2, y - 2))


def _claw(s, x, y, deg, spread, size, tones):
    """Pince à trois doigts crochus."""
    for turn in (-spread, spread, 0) if spread > 40 else (-spread, spread):
        F = at(x, y, deg + turn, size)
        bend = 0 if turn == 0 else math.copysign(3.2, -turn)
        tube(s, [F(0, 0), F(5, -bend * 0.5), F(9, bend * 0.3), F(11.5, bend * 1.5)], 1.7 * size, 0.7, tones)
    ball(s, x, y, 2.8 * size, 2.8 * size, STEEL)


def _teddy(s, x, y, deg):
    """Doudou confisqué, étiquette de saisie au cou."""
    T = at(x, y, deg)
    fur = RUST + [ORANGE[3]]
    for px, py, r in ((-4.6, 10.5, 2), (4.8, 10.5, 2), (-2.7, 15.4, 2.4), (2.9, 15.4, 2.4)):
        ball(s, *T(px, py), r, r, fur, line=RUST[0])
    ball(s, *T(0, 10.8), 4.4, 4.8, fur, line=RUST[0])
    for px in (-4.2, 4.2):
        ball(s, *T(px, 0.6), 2.1, 2.1, fur, line=RUST[0])
    ball(s, *T(0, 4), 5.6, 4.7, fur, line=RUST[0], lift=0.12)
    ball(s, *T(0.6, 5.8), 2.4, 1.8, [ORANGE[3], IVORY[2]], line=None)
    dots(s, INK, T(-2.4, 3.2), T(3, 3.2), T(0.6, 5.2))
    line(s, STEEL[5], T(3, 8.4), T(7, 9))
    plate(s, [T(6, 7), T(12, 7.6), T(12, 13.6), T(6, 13)], [STEEL[4], WHITE], bevel=1)
    line(s, RED[1], T(7.6, 9.4), T(10.4, 9.7))
    line(s, RED[1], T(7.6, 11.4), T(9.4, 11.6))


def _rotor(img, x, y, r, deg, phase):
    """Pale en rotation, posée sur le vide : disque translucide cerclé et deux traînées vives."""
    c, sn = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    u, v = ((XX - x) * c + (YY - y) * sn) / r, ((YY - y) * c - (XX - x) * sn) / (r * 0.24)
    d2, turn = u * u + v * v, (np.arctan2(v, u) / math.pi + phase * 0.27) % 1.0
    px = np.zeros((S, S, 4), np.uint8)
    for where, col in ((d2 <= 1, (*CYAN[3][:3], 60)), ((d2 <= 1) & (d2 > 0.66), (*CYAN[3][:3], 120)),
                       ((d2 <= 1) & (turn < 0.2), (*WHITE[:3], 225))):
        px[where & (np.asarray(img)[..., 3] < 120)] = col
    img.alpha_composite(Image.fromarray(px))


def _drone_hull(s, B, tilt, eye):
    """Coque émaillée HELIA : visière noire, objectif rouge, gyrophare."""
    plate(s, [B(-6, -9), B(-6, -14), B(-4, -16), B(-1, -16), B(1, -14), B(1, -9)], ORANGE, bevel=2)
    plate(s, [B(*q) for q in [(-20, 1), (-17, -8), (-7, -12), (7, -12), (18, -7), (21, 1), (17, 8), (6, 11), (-8, 11), (-18, 7)]],
          ENAMEL, bevel=9, smooth=True)
    plate(s, [B(*q) for q in [(-18, 6), (-6, 9), (8, 9), (17, 6), (12, 12), (2, 14), (-10, 12)]], BLACK, bevel=3, smooth=True)
    line(s, GOLD[2], B(-18, 5), B(-7, 8), B(7, 8), B(17, 5))
    helia(s, *(int(v) for v in B(-9, 0)), 3)
    line(s, STEEL[2], B(-1, -11), B(-2, -4), B(-1, 7))
    ball(s, *B(10, -1), 10, 9, BLACK, tilt, neon=MAGENTA[1])
    ball(s, *B(11, -1), 7.4, 7.4, STEEL)
    ball(s, *B(11.4, -1), 5.8, 5.8, [INK, RED[0], RED[1]], line=None)
    if eye > 0.5:
        ball(s, *B(11.8, -0.8), 3.6, 3.6, [RED[1], RED[2], RED[3]], line=None)
        ball(s, *B(12.2, -0.6), 1.6, 1.6, [WHITE], line=None)
    dots(s, WHITE, B(8.6, -4), B(9.6, -4), B(8.6, -3))
    plate(s, [B(1, -9), B(10, -11), B(19, -7), B(18, -5), B(10, -7), B(2, -5)], ENAMEL, bevel=2)


def _torn_rotor(s, x, y):
    """Moteur grillé : fumée, étincelles et pale qui s'envole."""
    for dx, dy, r in ((10, -11, 1.8), (6, -8, 2.8), (2, -4, 3.6)):
        ball(s, x + dx, y + dy, r, r * 0.9, STEEL[:4])
    plate(s, [(x + 7, y + 1), (x + 16, y + 6), (x + 16, y + 9), (x + 7, y + 4)], [CYAN[3], WHITE], bevel=1)
    burst(s, x, y + 1, 7, GOLD, 9)


def _drone(f):
    """Drone récupérateur : doudou confisqué dans une pince, l'autre pince part en avant à l'attaque."""
    (cx, cy, tilt), (ex, ey, wx, wy, deg, spread, size), (rx, ry, gx, gy), (tx, ty, swing), phase, eye = DRONE[f]
    s = _blank()
    B = at(cx, cy, tilt)
    hubs = [(B(-12, -21), 11), (B(17, -21), 11), (B(-26, -9), 11.4), (B(28, -9), 11.4)]
    for i, ((x, y), _) in enumerate(hubs):
        side = -1 if i % 2 == 0 else 1
        tube(s, [B(side * (6 if i < 2 else 14), -6), (x, y + 2)], 2.2, 1.6, dim(STEEL) if i < 2 else STEEL, smooth=False)
        plate(s, [(x - 2.5, y - 1), (x + 2.5, y - 1), (x + 2, y + 4), (x - 2, y + 4)], dim(GOLD) if i < 2 else GOLD, bevel=1.5)
    tube(s, [B(-9, 9), B(rx, ry), B(gx, gy)], 2, 1.6, dim(STEEL, 0.25))
    hx, hy = B(gx, gy)
    _claw(s, hx, hy, 90, 38 if f < 3 else 60, 0.72, STEEL)
    _teddy(s, hx + tx, hy + 5 + ty, swing)
    tube(s, [B(9, 10), B(ex, ey), B(wx, wy)], 2.4, 1.8, STEEL)
    ball(s, *B(ex, ey), 2.8, 2.8, GOLD)
    _claw(s, *B(wx, wy), deg, spread, size, ENAMEL)
    _drone_hull(s, B, tilt, eye)
    if f == 3:
        _torn_rotor(s, *hubs.pop()[0])
        burst(s, 66, 43, 11, GOLD, 4)
    lx, ly = B(12, -1)
    out = finish(s, [(lx, ly, 12, RED[2], 130 * eye)])
    for (x, y), r in hubs:
        _rotor(out, x, y - 2, r, tilt, phase)
    if f == 2:
        flare(out, lx, ly, 15, RED)
    return out


# ---------------------------------------------------------------- Publicité agressive

SUN = [GOLD[1], GOLD[2], GOLD[3], GOLD[4]]
BURNT = [MAGENTA[0], MAGENTA[1], RED[2], ORANGE[2], GOLD[3]]
GLOVE = [VIOLET[3], STEEL[4], STEEL[5], WHITE]

# doigts : (racine x, y, angle, longueur) dans le repère de la paume
FINGERS = {
    "open": ((2, 3, 38, 5), (3, 1, 12, 6.5), (3, -1.5, -14, 6.5), (0, -3, -72, 5)),
    "point": ((2, 2.6, 8, 2.6), (2, 0.6, 4, 3), (2, -2, -4, 8.5), (-1, -3, -62, 4)),
    "grab": ((1, 4, 78, 5.5), (3, 2, 34, 7), (3, -2, -22, 7), (0, -4, -80, 5.5)),
}

# rotation des rayons, soleil (x, y), gants gauche puis droit (geste, x, y, angle), fenêtres (x, y, slogan, rampe)
PUB = [
    (0, (35, 38), ("open", 12, 24, -112), ("point", 64, 50, -22), [(46, 5, "OFFRE !", MAGENTA)]),
    (15, (35, 39), ("open", 13, 29, -136), ("point", 65, 47, -40), [(51, 9, "-50%", MAGENTA)]),
    (8, (30, 35), ("grab", 12, 63, 62), ("grab", 54, 66, 20), [(45, 3, "OFFRE !", MAGENTA), (54, 18, "-50%", VIOLET)]),
    (4, (37, 43), ("open", 17, 21, -118), ("open", 63, 27, -55), [(45, 4, "404", RED)]),
]


def _popup(s, x, y, word, tones):
    """Fenêtre surgissante : barre de titre, croix de fermeture, slogan."""
    w = sum(len(FONT[c][0]) + 1 for c in word) + 5
    plate(s, [(x, y), (x + w, y), (x + w, y + 13), (x, y + 13)], [tones[1], tones[2], tones[2]], bevel=1.2, dome=0)
    line(s, tones[-1], (x + 1, y + 1), (x + w - 2, y + 1))
    dots(s, INK, (x + w - 3, y + 1), (x + w - 5, y + 1))
    text(s, x + 3, y + 5, word, WHITE)


def _glove(s, shoulder, gesture, x, y, deg):
    """Bras élastique et gant blanc de mascotte."""
    G = at(x, y, deg)
    elbow = ((x + shoulder[0]) / 2 + math.copysign(5, x - shoulder[0]), (y + shoulder[1]) / 2 + 4)
    tube(s, [shoulder, elbow, G(-3, 0)], 1.4, 1.4, [INK, NIGHT[1], NIGHT[3]])
    for fx, fy, turn, length in FINGERS[gesture]:
        F = at(*G(fx, fy), deg + turn)
        tube(s, [F(0, 0), F(length, 0)], 1.9, 1.7, GLOVE, line=GLOVE[0])
    ball(s, *G(0, 0), 4.3, 4.3, GLOVE, line=GLOVE[0])
    tube(s, [G(-4, -2.6), G(-4, 2.6)], 1.5, 1.5, MAGENTA[1:4])


def _sun_rays(s, cx, cy, turn, r, tones):
    """Couronne de rayons, un long sur deux."""
    for i in range(12):
        R = at(cx, cy, turn + i * 30)
        tip = r + (11 if i % 2 == 0 else 7)
        plate(s, [R(r - 2, -4), R(tip, 0), R(r - 2, 4)], tones, bevel=2)


def _mascot_eyes(s, cx, cy, mood):
    """Yeux en quartier de tarte, plissés de joie ou en croix."""
    for ex, ey in ((cx - 1, cy - 5), (cx + 9, cy - 5)):
        if mood == "joie":
            line(s, INK, (ex - 3, ey + 1), (ex - 1, ey - 1), (ex + 1, ey - 1), (ex + 3, ey + 1))
        elif mood == "ko":
            for k in (0, 1):
                line(s, INK, (ex - 3, ey - 3 + k), (ex + 3, ey + 3 + k))
                line(s, INK, (ex - 3, ey + 3 + k), (ex + 3, ey - 3 + k))
        else:
            ball(s, ex, ey, 3.8, 5.6, [WHITE])
            ball(s, ex + 1, ey + 0.6, 2.4, 3.8, [INK], line=None)
            plate(s, [(ex + 1, ey), (ex + 5, ey - 4), (ex + 5, ey + 0.5)], [WHITE], bevel=1, line=None)


def _mascot_face(s, cx, cy, mood):
    """Visage de mascotte rétro : pommettes roses et sourire commercial."""
    ball(s, cx, cy, 18, 18, SUN)
    _mascot_eyes(s, cx, cy, mood)
    for x in (cx - 8, cx + 14):
        ball(s, x, cy + 3, 2.6, 1.8, [MAGENTA[3]], line=None)
    if mood == "ko":
        ball(s, cx + 4, cy + 8, 5, 4, [INK, MAGENTA[0], MAGENTA[0]])
        return
    plate(s, [(cx - 7, cy + 3), (cx + 4, cy + 6), (cx + 14, cy + 3), (cx + 11, cy + 10), (cx + 4, cy + 13), (cx - 3, cy + 10)],
          [INK, MAGENTA[0], MAGENTA[0]], bevel=2, smooth=True)
    plate(s, [(cx - 5, cy + 4.5), (cx + 4, cy + 7), (cx + 12, cy + 4.5), (cx + 11, cy + 7.5), (cx + 4, cy + 9.5), (cx - 3, cy + 7.5)],
          [WHITE], bevel=1, smooth=True, line=None)
    ball(s, cx + 5, cy + 12, 3.5, 1.6, [MAGENTA[2]], line=None)


def _mascot_maw(s, cx, cy):
    """La même, déraillée : yeux hypnotiques, gueule dentée, langue en ticket de conditions générales."""
    ball(s, cx, cy + 2, 19, 21, BURNT)
    lip = [(cx - 13, cy + 3), (cx - 4, cy + 3), (cx + 8, cy - 1), (cx + 19, cy - 7), (cx + 22, cy + 6), (cx + 15, cy + 20),
           (cx + 2, cy + 23), (cx - 9, cy + 15)]
    plate(s, lip, [INK, INK, MAGENTA[0]], bevel=4, smooth=True)
    for i in range(6):
        x, y = cx - 10 + i * 5.4, cy + 3.4 - max(0, i - 1) * 2.2
        plate(s, [(x, y), (x + 5, y - 1), (x + 3, y + 7)], IVORY[1:] + [WHITE], bevel=1.2)
        x, y = cx - 6 + i * 4.4, cy + 19 + (2.5 if 0 < i < 4 else 0) - max(0, i - 3) * 3
        plate(s, [(x, y), (x + 4.6, y - 1), (x + 2, y - 7)], IVORY[1:] + [WHITE], bevel=1.2)
    for ex, ey, r in ((cx - 4, cy - 8, 6), (cx + 9, cy - 11, 7.2)):
        for k, tone in ((1, WHITE), (0.74, MAGENTA[2]), (0.5, WHITE), (0.28, INK)):
            ball(s, ex, ey, r * k, r * k, [tone], line=INK if k == 1 else None)


def _projector(s, x):
    """Socle volant qui projette la mascotte."""
    ball(s, x, 73, 14, 4.8, STEEL)
    ball(s, x, 71.5, 10, 2.8, [GOLD[2], GOLD[3], GOLD[4]])
    dots(s, CYAN[3], (x - 9, 75), (x - 3, 76), (x + 3, 76), (x + 9, 75))


def _pub(f):
    """Publicité : mascotte-soleil joviale, puis gueule dentée qui déroule ses conditions générales."""
    turn, (cx, cy), left, right, popups = PUB[f]
    holo, ads, s = _blank(), _blank(), _blank()
    _glove(holo, (cx - 12, cy + 8), *left)
    _glove(holo, (cx + 12, cy + 10), *right)
    _sun_rays(holo, cx, cy, turn, 18, [ORANGE[1], ORANGE[2], GOLD[2], GOLD[3]] if f != 2 else BURNT[:4])
    if f == 2:
        _mascot_maw(holo, cx, cy)
        paper(holo, 4.5, (cx + 6, cy + 16), (cx + 18, cy + 17), (cx + 28, cy + 10), (cx + 36, cy + 11), (cx + 43, cy + 20))
    else:
        _mascot_face(holo, cx, cy, ("", "joie", "", "ko")[f])
    for popup in popups:
        _popup(ads, *popup)
    _projector(s, cx)
    s = finish(s)
    for layer in (fringes(holo) if f < 3 else slices(holo, 3), fringes(ads)):
        s.alpha_composite(scanlines(layer))
    return s


# ---------------------------------------------------------------- Huissier automate

COAT = [INK, NIGHT[0], NIGHT[1], NIGHT[2], NIGHT[3]]
FACE = [RUST[1], ORANGE[3], IVORY[1], IVORY[2], WHITE]
WOOD = [RUST[0], RUST[1], RUST[2], RUST[3]]

# essieu (x, y), inclinaison, angle de la roue, chapeau (x, y, angle ; repère du corps), bras au papier ou au chapeau (coude,
# main), bras au tampon (coude, main), angle du tampon, basques (dx, dy), mâchoire, clé du mécanisme (x, y, ouverture)
HUISSIER = [
    ((37, 64), 0, 0, (2, -51, 0), ((-15, -28), (-20, -22)), ((17, -23), (24, -31)), 0, (0, 0), 0, (-9, -36, 1.0)),
    ((37, 64), 5, 24, (2, -51, 2), ((-15, -29), (-21, -24)), ((17, -22), (24, -28)), 8, (-2, -1), 0, (-9, -36, 0.4)),
    ((28, 64), 15, 50, (-13, -50, -26), ((-15, -33), (-14, -43)), ((16, -26), (22, -21)), None, (-7, -6), 4, (-8, -22, 1.0)),
    ((46, 64), -20, 80, (-6, -56, -30), ((-15, -30), (-21, -34)), ((14, -40), (17, -48)), -34, (5, -2), 3, (-9, -21, 1.0)),
]


def _winding_key(s, x, y, deg, spread):
    """Clé de jouet mécanique plantée dans le dos ; elle tourne quand il réfléchit."""
    K = at(x, y, deg)
    tube(s, [K(2, 0), K(-6, 0)], 1.4, 1.4, GOLD, smooth=False)
    for side in (-1, 1):
        tube(s, ellipse(*K(-8, side * 4.2 * spread), 3, 3.6 * spread, deg), 1.3, 1.3, GOLD, smooth=False)


def _monowheel(s, x, y, spin):
    """Grosse roue unique : pneu cranté, jante dorée, rayons et moyeu lumineux."""
    ball(s, x, y, 13.4, 13.4, COAT[:4])
    for i in range(18):
        W = at(x, y, spin + i * 20)
        line(s, INK, W(11, 0), W(12, 0))
    tube(s, ellipse(x, y, 9, 9), 1.3, 1.3, GOLD[:4], smooth=False)
    ball(s, x, y, 7.6, 7.6, [INK, NIGHT[0]], line=None)
    for i in range(5):
        W = at(x, y, spin + i * 72)
        tube(s, [W(2, 0), W(7.6, 0)], 1, 1, STEEL, smooth=False, line=None)
    ball(s, x, y, 3.2, 3.2, STEEL)
    dots(s, RED[2], (x, y), (x - 1, y), (x, y - 1), (x - 1, y - 1))


def _top_hat(s, H):
    """Haut-de-forme lustré à ruban rouge."""
    plate(s, [H(-7, 0), H(-8, -13), H(9, -13), H(8, 0)], COAT, bevel=3, dome=0.8)
    plate(s, [H(-7, -4), H(8, -4), H(8, 0), H(-7, 0)], RED[:3], bevel=1, dome=0.8, line=None)
    line(s, NIGHT[4], H(-4, -5), H(-5, -12))
    tube(s, [H(-11, -0.5), H(-5, 1), H(6, 1), H(12, -0.5)], 1.5, 1.5, COAT)


def _stamp(s, x, y, deg):
    """Tampon géant : manche tourné, bloc de bois, encre fraîche."""
    T = at(x, y, deg)
    tube(s, [T(0, -4), T(0, 5)], 2, 2.4, WOOD, smooth=False)
    ball(s, *T(0, -6), 3.8, 3.6, WOOD + [ORANGE[3]])
    plate(s, [T(-9, 5), T(9, 5), T(10, 11), T(-10, 11)], WOOD + [ORANGE[3]], bevel=2)
    plate(s, [T(-10, 11), T(10, 11), T(10, 14), T(-10, 14)], RED[:3], bevel=1.2)
    dots(s, RED[2], T(-6, 15), T(-6, 16), T(4, 15))


def _stamp_blow(s, x, y):
    """Le même tampon lancé vers le joueur : on lit la sentence sur sa semelle."""
    tube(s, [(x - 19, y - 9), (x - 8, y - 3)], 2.4, 3, WOOD, smooth=False)
    plate(s, [(x - 16, y - 12), (x + 11, y - 12), (x + 14, y - 8), (x + 14, y + 9), (x - 13, y + 9), (x - 16, y + 5)],
          WOOD + [ORANGE[3]], bevel=2)
    plate(s, [(x - 13, y - 9), (x + 14, y - 9), (x + 14, y + 9), (x - 13, y + 9)], [RED[1], RED[2], RED[2]], bevel=1.5, dome=0.1)
    text(s, x - 9, y - 5, "SAISI", WHITE, tall=2)
    dots(s, RED[2], (x - 8, y + 10), (x - 8, y + 11), (x + 5, y + 10), (x + 9, y + 10), (x + 9, y + 11), (x + 9, y + 12))


def _bailiff_head(s, B, jaw):
    """Masque de marionnette : grand nez, monocle, moustache blanche en croc et mâchoire articulée."""
    ball(s, *B(1, -53), 5.5, 5.5, RED + [WHITE])
    plate(s, [B(-3, -41), B(6, -40), B(7, -34 + jaw), B(1, -33 + jaw)], FACE, bevel=2)
    if jaw:
        plate(s, [B(-1, -40), B(7, -39), B(7, -36 + jaw / 2), B(0, -36 + jaw / 2)], [INK], bevel=1, line=None)
    face = [(-6, -45), (-5, -51), (2, -53), (8, -50), (9, -47), (14, -45), (16, -42), (14, -40), (8, -41), (4, -39), (-3, -39)]
    plate(s, [B(*q) for q in face], FACE, bevel=4, smooth=True)
    ball(s, *B(-5, -45), 1.8, 2.5, FACE)
    ball(s, *B(5, -46.5), 3.4, 3.4, GOLD)
    ball(s, *B(5.2, -46.4), 2.2, 2.2, [RED[1], RED[2], RED[3]], line=None)
    line(s, GOLD[2], B(2, -44), B(0, -38), B(2, -33))
    tube(s, [B(8, -40), B(3, -38), B(-1, -38), B(-3, -41)], 1.7, 0.7, GLOVE)
    tube(s, [B(8, -40), B(13, -37), B(17, -38), B(18, -41)], 1.7, 0.7, GLOVE)


def _frock_tails(s, B, sway):
    """Basques de la queue-de-pie, qui claquent avec le mouvement."""
    dx, dy = sway
    for ox in (3, 0):
        plate(s, [B(-7 + ox, -22), B(0 + ox, -14), B(-3 + ox + dx, -6 + dy), B(-9 + ox + dx, 0 + dy), B(-13 + ox + dx, -2 + dy), B(-10 + ox, -12)],
              COAT, bevel=3)


def _frock_coat(s, B):
    """Redingote, plastron blanc, jabot et chaîne de montre."""
    torso = [(-9, -33), (-5, -37), (6, -37), (11, -33), (11, -25), (8, -15), (-6, -14), (-9, -24)]
    plate(s, [B(*q) for q in torso], COAT, bevel=6, neon=MAGENTA[1])
    plate(s, [B(1, -37), B(8, -36), B(9, -26), B(6, -20), B(3, -26)], [STEEL[3], STEEL[4], STEEL[5], WHITE], bevel=2)
    for y, r in ((-35, 2.6), (-32, 2.3), (-29, 1.8)):
        ball(s, *B(5, y), r + 0.8, r, [STEEL[3], STEEL[5], WHITE], line=STEEL[2])
    dots(s, GOLD[3], B(1, -20), B(3, -19), B(5, -19), B(7, -20))


def _sheets(s, *poses):
    """Assignations envolées : feuilles volantes (x, y, angle)."""
    for x, y, deg in poses:
        P = at(x, y, deg)
        plate(s, [P(-4, -5), P(4, -5), P(4, 5), P(-4, 5)], [STEEL[4], STEEL[5], WHITE], bevel=1.5)
        for v in (-3, -1, 1):
            line(s, STEEL[2], P(-2, v), P(2, v))


def _huissier(f):
    """Huissier sur monoroue : chapeau levé sur son gyrophare avant de tamponner."""
    (hx, hy), tilt, spin, hat, (elbow, hand), (elbow2, hand2), turn, sway, jaw, key = HUISSIER[f]
    s = _blank()
    B = at(hx, hy + 4, tilt)
    tube(s, [(hx, hy), B(0, -16)], 2.4, 3, STEEL, smooth=False)
    if f < 2:
        px, py = B(*hand)
        paper(s, 5, (px - 1, py - 7), (px - 3, py + 4), (px + 1, py + 14), (px - 2, py + 25))
        ball(s, px - 1, py + 23, 3, 3, RED)
    if f == 3:
        _sheets(s, (9, 44, -24), (11, 66, 32), (71, 68, -50))
    _frock_tails(s, B, sway)
    _winding_key(s, *B(*key[:2]), tilt, key[2])
    _monowheel(s, hx, hy, spin)
    tube(s, [(hx + 1, hy), B(1, -14)], 1.8, 2.2, STEEL, smooth=False)
    tube(s, [B(-7, -32), B(*elbow), B(*hand)], 3.2, 2.4, dim(COAT, 0.2))
    _frock_coat(s, B)
    _bailiff_head(s, B, jaw)
    _top_hat(s, at(*B(hat[0], hat[1]), tilt + hat[2]))
    ball(s, *B(*hand), 2.8, 2.6, GLOVE)
    if turn is not None:
        _stamp(s, *B(*hand2), tilt + turn)
    tube(s, [B(8, -31), B(*elbow2), B(*hand2)], 3.4, 2.6, COAT, neon=MAGENTA[1])
    ball(s, *B(*hand2), 3, 2.8, GLOVE)
    if turn is None:
        _stamp_blow(s, 63, 53)
    if f == 3:
        burst(s, 65, 47, 12, GOLD, 4)
    (mx, my), (gx, gy) = B(5.2, -46.4), B(1, -56)
    out = finish(s, [(mx, my, 7, RED[2], 80), (gx, gy, 15, RED[2], 170 if f == 2 else 0)])
    if f == 2:
        flare(out, gx, gy, 20, RED)
    return out


# ---------------------------------------------------------------- Usager rémanent

GHOST = [NIGHT[1], VIOLET[0], VIOLET[1], VIOLET[2], VIOLET[3], CYAN[3], CYAN[4], WHITE]
CLOTH = [NIGHT[1], NIGHT[2], NIGHT[3], NIGHT[4], STEEL[3]]

# hanches (x, y), inclinaison, bras levé (coude, main), bras à la mallette (coude, main), mallette (angle, ouverte), pieds
USAGER = [
    ((35, 53), -4, ((21, -20), (26, -31)), ((-13, -13), (-13, -3)), (0, False), ((-5, 25), (6, 25))),
    ((35, 53), 4, ((20, -23), (23, -34)), ((-13, -12), (-14, -2)), (6, False), ((-5, 25), (6, 25))),
    ((39, 55), 26, ((17, -24), (24, -32)), ((12, -10), (17, -14)), (-26, True), ((-9, 21), (6, 25))),
    ((48, 54), -18, ((15, -27), (25, -34)), ((-14, -18), (-19, -14)), (44, False), ((-3, 25), (9, 23))),
]
# visage effacé, du front au menton : (teinte, longueur de la traînée) ; œil et bouche ne sont plus que des coups de gomme
SMEAR = ((VIOLET[4], 9), (WHITE, 13), (CYAN[4], 16), (VIOLET[1], 19), (VIOLET[0], 14), (WHITE, 11), (VIOLET[4], 17), (CYAN[4], 13),
         (VIOLET[1], 17), (WHITE, 12), (VIOLET[3], 8))


def _briefcase(s, x, y, deg, opened):
    """Mallette de cuir ; ouverte, elle crache la lumière et les tickets."""
    C = at(x, y, deg)
    tube(s, ellipse(*C(0, 2), 3.4, 3, deg, 180, 360), 0.9, 0.9, CLOTH[2:], smooth=False)
    plate(s, [C(-10, 3), C(10, 3), C(11, 16), C(-11, 16)], CLOTH, bevel=2.5)
    line(s, STEEL[4], C(-10, 8), C(10, 8))
    dots(s, WHITE, C(-5, 8), C(-5, 9), C(5, 8), C(5, 9))
    if opened:
        plate(s, [C(-10, 3), C(10, 3), C(8, 7), C(-8, 7)], [WHITE], bevel=1, line=None)


def _commuter(s, B, arm, feet):
    """Corps de l'usager : jambes, imperméable ceinturé, cravate."""
    for (x, y), hip in zip(feet, (-4, 5)):
        tube(s, [B(hip, 8), B(x, y)], 3.4, 2.4, CLOTH, smooth=False)
        ball(s, *B(x + 2, y), 4, 2, CLOTH)
    coat = [(-10, -21), (-5, -25), (7, -25), (11, -21), (9, -6), (13, 13), (4, 15), (-6, 15), (-13, 12), (-9, -6)]
    plate(s, [B(*q) for q in coat], CLOTH, bevel=7)
    plate(s, [B(-1, -25), B(7, -25), B(5, -11)], [STEEL[5], WHITE], bevel=1)
    plate(s, [B(2, -24), B(4.5, -24), B(5.5, -13), B(4, -10), B(2.8, -13)], [NIGHT[1], NIGHT[2]], bevel=1, line=None)
    line(s, INK, B(-2, -25), B(4, -10), B(4, 14))
    plate(s, [B(-9, -8), B(9, -8), B(9.5, -5), B(-9.5, -5)], CLOTH[:4], bevel=1.2)
    dots(s, STEEL[5], B(4, -7), B(5, -7), B(4, -6), B(5, -6))
    tube(s, [B(8, -21), B(*arm[0]), B(*arm[1])], 3.3, 2.4, CLOTH)
    ball(s, *B(*arm[1]), 2.7, 2.7, [STEEL[4], STEEL[5], WHITE])


def _bowler_head(s, B):
    """Tête baissée sous un chapeau melon."""
    ball(s, *B(1.5, -31), 6.4, 7.2, [STEEL[2], STEEL[3], STEEL[4], STEEL[5]])
    ball(s, *B(1, -37), 7.6, 6.6, CLOTH)
    tube(s, [B(-9, -36), B(-4, -35), B(6, -35), B(12, -36)], 1.4, 1.2, CLOTH)


def _erased_face(img, x, y):
    """Visage effacé d'un revers de main : chaque ligne traîne vers la droite et s'éteint."""
    for j, (col, length) in enumerate(SMEAR):
        left = int(x - math.sqrt(1 - ((j - 5) / 6.0) ** 2) * 4.5)
        veil(img, [(left + i, y + j - 5, col, 1.9 * (1 - i / length)) for i in range(length)])


def _usager_figure(f):
    """L'usager seul, en lumière : poignée de métro accrochée au vide ou charge tête baissée."""
    (x, y), tilt, arm, (elbow, hand), (swing, opened), feet = USAGER[f]
    s = _blank()
    B = at(x, y, tilt)
    if f < 2:
        gx, gy = B(*arm[1])
        tube(s, [(gx, gy - 10), (gx + 1 - 2 * f, 0)], 1.7, 1.7, STEEL[2:], smooth=False)
        tube(s, ellipse(gx, gy - 5, 5.8, 5.4), 0.9, 0.9, STEEL[2:], smooth=False)
    if not opened:
        tube(s, [B(-8, -20), B(*elbow), B(*hand)], 3.2, 2.4, dim(CLOTH, 0.3))
        _briefcase(s, *B(*hand), swing, opened)
    _commuter(s, B, arm, feet)
    _bowler_head(s, B)
    if opened:
        tube(s, [B(8, -20), B(*elbow), B(*hand)], 3.2, 2.4, CLOTH)
        _briefcase(s, *B(*hand), swing, opened)
        ball(s, *B(5, -30), 4, 5.6, [INK], deg=20, line=WHITE)
    return spectral(add_outline(s, INK), GHOST, top=8)


def _ghost_copy(px, dx, col, a):
    """Double monochrome décalé d'un voyageur."""
    px = _shift(px, dx)
    tone = px[..., :3].max(2, keepdims=True) / 255.0
    return np.dstack([(np.array(col[:3]) * tone).astype(np.uint8), (px[..., 3] * a).astype(np.uint8)])


def _crowd(img):
    """La foule de l'heure de pointe : deux doubles derrière l'usager, chacun masqué par le suivant."""
    front = np.asarray(img)
    out = np.zeros_like(front)
    for layer in (_ghost_copy(front, -16, MAGENTA[2], 0.6), _ghost_copy(front, -8, CYAN[2], 0.8), front):
        out = np.where(layer[..., 3:] > 0, layer, out)
    return Image.fromarray(out)


def _usager(f):
    """Usager rémanent : seul au repos, foule de l'heure de pointe quand il charge."""
    s = _usager_figure(f)
    (x, y), tilt = USAGER[f][:2]
    if f == 2:
        s = _crowd(s)
    else:
        _erased_face(s, *at(x, y, tilt)(3, -30))
    s = fringes(s) if f < 3 else slices(s, 12, 7)
    dust(s, f)
    return s


# ---------------------------------------------------------------- Nid de câbles

SHEATH = [NIGHT[0], NIGHT[1], NIGHT[2], NIGHT[3], NIGHT[4], STEEL[3]]
WIRES = [MAGENTA, CYAN, GOLD, VIOLET, ORANGE, GREEN]

# pelote (x, y), box (x, y, angle), antennes (angles), pattes du fond puis de devant (genou, pied), voyants
CABLES = [
    ((30, 48), (52, 46, 6), (-28, 12),
     [((16, 20), (11, 70)), ((32, 9), (41, 70)), ((47, 13), (50, 70)), ((61, 20), (66, 70))],
     [((10, 30), (6, 74)), ((20, 36), (20, 74)), ((52, 33), (56, 74)), ((68, 31), (74, 74))], GREEN),
    ((30, 50), (52, 49, 9), (-36, 18),
     [((15, 23), (11, 70)), ((32, 12), (41, 70)), ((48, 16), (50, 70)), ((62, 23), (66, 70))],
     [((9, 33), (6, 74)), ((19, 39), (20, 74)), ((53, 36), (56, 74)), ((69, 34), (74, 74))], GREEN),
    ((27, 42), (48, 36, -20), (-74, -44),
     [((13, 23), (9, 70)), ((22, 56), (33, 71)), ((41, 7), (62, 9)), ((56, 14), (69, 25))],
     [((8, 40), (6, 74)), ((19, 57), (20, 74)), ((52, 46), (69, 44)), ((46, 62), (66, 62))], RED),
    ((31, 55), (51, 57, 30), (-70, 44),
     [((15, 32), (7, 40)), ((26, 25), (19, 14)), ((44, 27), (55, 18)), ((62, 33), (72, 41))],
     [((11, 50), (6, 62)), ((18, 64), (11, 73)), ((44, 72), (55, 74)), ((66, 54), (73, 66))], [NIGHT[2]] * 4),
]
# nappes de la pelote : axe, renflements des brins, arc, fil de couleur glissé entre deux brins
BUNDLES = (
    (20, (-0.95, -0.7, -0.45, -0.2, 0.05, 0.3, 0.55, 0.8), 0, 180, CYAN),
    (112, (0.85, 0.6, 0.35), 25, 165, MAGENTA),
    (-32, (-0.9, -0.65, -0.4), 15, 140, ORANGE),
)


def _wire_leg(s, hip, knee, foot, wire, k):
    """Patte d'araignée : gaine noire, fil de couleur apparent, prise au bout."""
    tones = dim(SHEATH, k)
    path = spline([hip, knee, foot])
    tube(s, path, 2.6, 1.8, tones, smooth=False)
    line(s, dim(wire, k)[2], *path[2:-2])
    deg = math.degrees(math.atan2(path[-1][1] - path[-3][1], path[-1][0] - path[-3][0]))
    P = at(*foot, deg)
    plate(s, [P(-7, -2.4), P(-1, -2.8), P(-1, 2.8), P(-7, 2.4)], dim(wire, k)[:4], bevel=1.4)
    plate(s, [P(-1, -1.8), P(3, -1.8), P(3, 1.8), P(-1, 1.8)], dim(STEEL[2:], k), bevel=1)


def _tangle(s, x, y, r, hot):
    """Pelote de câbles : trois nappes de brins ; à l'attaque, elle s'entrouvre sur un cœur de plasma."""
    ball(s, x, y, r, r, [INK, NIGHT[0], NIGHT[1]])
    if hot:
        for k, tone in ((0.8, CYAN[1]), (0.6, CYAN[2]), (0.42, CYAN[3]), (0.24, WHITE)):
            ball(s, x + 2, y, r * k, r * k, [tone], line=None)
    for axis, swells, start, end, wire in BUNDLES:
        for i, swell in enumerate(swells):
            if hot and abs(swell) < 0.5:
                continue
            tube(s, ellipse(x, y, r, r * swell, axis, start, end), 1.9, 1.9, SHEATH, smooth=False)
            if i == len(swells) // 2 + 1:
                tube(s, ellipse(x, y, r, r * (swell - 0.12), axis, start, end), 0.9, 0.9, wire[:4], smooth=False)


def _router(s, x, y, deg, antennas, leds):
    """Vieille box internet en guise de tête : antennes et voyants pour yeux."""
    R = at(x, y, deg)
    for ox, turn in zip((-7, 6), antennas):
        A = at(*R(ox, -5), deg + turn)
        tube(s, [A(0, 0), A(0, -15)], 1.6, 1.1, STEEL[:5], smooth=False)
        ball(s, *A(0, -15), 1.8, 1.8, leds[1:4])
    for ox in (2, 9):
        tube(s, [R(ox, 7), R(ox + 3, 11), R(ox + 1, 15)], 1.7, 1.3, SHEATH)
        tube(s, [R(ox + 1, 15), R(ox - 1, 18)], 1.2, 0.7, GOLD, smooth=False)
    plate(s, [R(-12, -5), R(-10, -7), R(11, -7), R(13, -4), R(13, 6), R(10, 8), R(-11, 8), R(-13, 5)], ENAMEL, bevel=3, dome=0.6)
    plate(s, [R(-10, -2), R(12, -3), R(12, 5), R(-10, 5)], [INK, NIGHT[0]], bevel=1.5)
    for ox, r in ((-7, 1.2), (-3.4, 1.4), (1.6, 2.4), (8, 2.6)):
        ball(s, *R(ox, 1.4), r, r, leds[1:4], line=None)
        if r > 2:
            dots(s, WHITE, R(ox - 0.6, 0.8))
    for i in range(3):
        line(s, STEEL[1], R(-9 + i * 3, -4.5), R(-8 + i * 3, -4.5))


def _cables(f):
    """Araignée de câbles : elle se cabre et tend un mur d'éclairs entre ses prises."""
    (x, y), (hx, hy, turn), antennas, far, near, leds = CABLES[f]
    s = _blank()
    for i, (knee, foot) in enumerate(far):
        _wire_leg(s, (x - 6 + i * 4, y - 6), knee, foot, WIRES[i + 1], 0.5)
    _tangle(s, x, y, 15, f == 2)
    for i, (knee, foot) in enumerate(near):
        _wire_leg(s, (x - 9 + i * 6, y + 3), knee, foot, WIRES[(i * 2) % 5], 0)
    _router(s, hx, hy, turn, antennas, leds)
    glows = [(*at(hx, hy, turn)(5, 1), 11, leds[2], 90 if f < 3 else 0)]
    if f == 2:
        tips = [(65, 10), (72, 27), (72, 44), (69, 62)]
        for i, (p0, p1) in enumerate(zip(tips, tips[1:])):
            bolt(s, p0, p1, CYAN, i + 2, 4)
        glows += [(px, py, 9, CYAN[2], 150) for px, py in tips]
    if f == 3:
        bolt(s, (24, 50), (12, 28), GOLD, 3, 4)
        burst(s, 62, 50, 11, GOLD, 6)
    return finish(s, glows)


# ---------------------------------------------------------------- Brancardier automate

SCRUB = ramp("#12323f #1b5663 #2c8588 #62b9b2 #bfeadf")
STRAP = [RUST[0], RUST[1], ORANGE[1], ORANGE[2]]
LCD = {
    "accueil": ("..##.....##..", ".#..#...#..#.", ".............", ".............", ".#.........#.", "..#.......#..", "...#######..."),
    "clin": (".............", ".####...####.", ".............", ".............", ".#.........#.", "..#.......#..", "...#######..."),
    "rage": ("##.........##", ".###.....###.", "..##.....##..", ".............", "#############", "#.#.#.#.#.#.#", ".#.#.#.#.#.#."),
    "panne": ("#.#.......#.#", ".#.........#.", "#.#.......#.#", ".............", ".............", "..#########..", "............."),
}

# châssis (x, y, angle), angle du dossier, écran (x, y, angle), visage, bras proche et lointain (épaule, coude, main), sangles
BRANCARD = [
    ((41, 63, 0), -101, (18, 13, 0), "accueil", ((18, 34), (31, 46), (47, 46)), ((21, 32), (37, 32), (46, 23)), ()),
    ((41, 63, 0), -99, (18, 14, 3), "clin", ((18, 35), (31, 44), (47, 41)), ((21, 33), (38, 34), (48, 27)), ()),
    ((37, 62, -3), -49, (17, 23, -8), "rage", ((34, 60), (48, 70), (66, 67)), ((46, 20), (57, 8), (68, 13)),
     (((30, 49), (43, 37), (56, 40), (69, 29)), ((28, 51), (42, 47), (57, 52), (72, 42)))),
    ((41, 59, -12), -110, (16, 20, -14), "panne", ((18, 38), (34, 33), (46, 22)), ((21, 36), (31, 21), (36, 11)), ()),
]


def _caster(s, x, y, tones):
    """Roulette de brancard."""
    tube(s, [(x, y - 6), (x, y)], 1.6, 1.6, STEEL[:4], smooth=False)
    ball(s, x, y, 4.4, 4.4, tones)
    ball(s, x, y, 1.8, 1.8, STEEL[2:], line=None)


def _screen_face(s, E, mood):
    """Écran d'accueil : le sourire du personnel soignant, en treize pixels de large."""
    plate(s, [E(-12, -8), E(-10, -10), E(10, -10), E(12, -8), E(12, 7), E(10, 9), E(-10, 9), E(-12, 7)], ENAMEL, bevel=2.5)
    plate(s, [E(-9.5, -7.5), E(9.5, -7.5), E(9.5, 6.5), E(-9.5, 6.5)], [INK, NIGHT[0]], bevel=1.5)
    col = {"rage": RED[2], "panne": STEEL[3]}.get(mood, GREEN[2])
    for j, row in enumerate(LCD[mood]):
        dots(s, col, *[E(i - 6, j - 4) for i, bit in enumerate(row) if bit == "#"])
    if mood == "panne":
        line(s, STEEL[5], E(1, -7), E(4, -3), E(0, 0), E(5, 6))
        line(s, STEEL[3], E(4, -3), E(9, -5))


def _nurse_arm(s, shoulder, elbow, hand, tones):
    """Bras articulé : tube d'acier, brassard, gant blanc aux doigts écartés."""
    tube(s, [shoulder, elbow], 2.4, 2.2, tones, smooth=False)
    tube(s, [elbow, hand], 2.2, 1.8, tones, smooth=False)
    ball(s, *elbow, 3, 3, SCRUB)
    deg = math.degrees(math.atan2(hand[1] - elbow[1], hand[0] - elbow[0]))
    P = at(*hand, deg)
    for turn in (-50, -8, 34):
        F = at(*P(2, 0), deg + turn)
        tube(s, [F(0, 0), F(6, 0)], 1.5, 1.1, GLOVE, line=GLOVE[0])
    ball(s, *P(1, 0), 3.2, 3, GLOVE)
    tube(s, [P(-3, -2.2), P(-3, 2.2)], 1.6, 1.6, SCRUB[1:], smooth=False)


def _fangs(s, P, xs, y, h):
    """Barreaux de lit limés en crocs."""
    for x in xs:
        plate(s, [P(x - 3.4, y), P(x + 3.4, y), P(x + 0.8, y + h)], [STEEL[2], STEEL[3], STEEL[4], STEEL[5], WHITE], bevel=1.8)


def _bed_frame(s, F, biting):
    """Châssis à ciseaux, matelas et drap ; à l'attaque, les barrières relevées font des crocs."""
    tube(s, [F(-20, -4), F(18, 8)], 1.6, 1.6, dim(STEEL, 0.35), smooth=False)
    tube(s, [F(22, -4), F(-16, 8)], 1.6, 1.6, STEEL[:5], smooth=False)
    tube(s, [F(-24, 8), F(28, 8)], 1.5, 1.5, STEEL, smooth=False)
    plate(s, [F(-20, -13), F(32, -13), F(35, -10), F(34, -4), F(-20, -4)], SCRUB, bevel=3)
    drape = [(-16, -14), (14, -14), (18, -9), (17, -4), (12, 1), (7, -3), (1, 2), (-5, -3), (-11, 0), (-16, -5)]
    plate(s, [F(*q) for q in drape], ENAMEL[1:], bevel=3, dome=0.7)
    for ox, oy in ((0, -10), (0, -9), (0, -8), (0, -7), (0, -6), (-2, -8), (-1, -8), (1, -8), (2, -8)):
        dots(s, GREEN[1], F(ox, oy), F(ox + 0.6, oy))
    tube(s, [F(-26, -3), F(35, -3)], 1.7, 1.7, STEEL, smooth=False)
    if biting:
        _fangs(s, F, (-3, 6, 15, 24, 32), -12, -11)
        return
    for i in range(5):
        tube(s, [F(19 + i * 4, -3), F(19 + i * 4, 4)], 0.9, 0.9, STEEL[1:], smooth=False)
    tube(s, [F(18, 4), F(36, 4)], 1.2, 1.2, STEEL[1:], smooth=False)


def _backrest(s, R, biting):
    """Dossier inclinable et oreiller : chaise longue au repos, mâchoire supérieure à l'attaque."""
    end = 46 if biting else 35
    plate(s, [R(-2, -5), R(end - 1, -6), R(end + 3, -3), R(end + 3, 2), R(end, 5), R(-2, 5)], SCRUB, bevel=3)
    tube(s, [R(0, -5), R(end + 1, -6)], 1.5, 1.5, STEEL, smooth=False)
    if biting:
        _fangs(s, R, (12, 21, 30, 39, 46), 4, 11)
    else:
        plate(s, [R(20, 3), R(31, 2), R(34, 5), R(32, 9), R(21, 10), R(18, 6)], ENAMEL[1:], bevel=4, smooth=True)
    plate(s, [R(9, -5), R(13, -5), R(13, 6), R(9, 6)], STRAP, bevel=1.5)


def _strap(s, path):
    """Sangle de contention lancée, boucle en tête."""
    tube(s, path, 2, 1.6, STRAP)
    x, y = path[-1]
    plate(s, [(x - 3, y - 3), (x + 4, y - 4), (x + 5, y + 2), (x - 2, y + 3)], GOLD, bevel=1.4)
    dots(s, INK, (x, y - 1), (x + 1, y - 1), (x + 1, y), (x, y))


def _brancard(f):
    """Brancardier : chaise longue accueillante, puis gueule à barreaux qui lance ses sangles."""
    (x, y, tilt), lean, (ex, ey, turn), mood, near, far, straps = BRANCARD[f]
    s = _blank()
    F = at(x, y, tilt)
    R = at(*F(-18, -9), lean)
    for wx in (-18, 24):
        _caster(s, *F(wx, 9), dim(COAT, 0.2))
    _nurse_arm(s, *far, dim(STEEL, 0.4))
    if straps:
        plate(s, [R(0, 0), R(45, 3), F(17, -26), F(32, -10), F(-12, -8)], [INK, RED[0], RED[0], RED[1]], bevel=8)
        for path in straps:
            _strap(s, path)
    mast = [R(8 if straps else 34, 0), (ex, ey)]
    if straps:
        tube(s, mast, 2, 2, STEEL, smooth=False)
    _backrest(s, R, bool(straps))
    _bed_frame(s, F, bool(straps))
    for wx in (-23, 28):
        _caster(s, *F(wx, 10.4), COAT)
    if not straps:
        tube(s, mast, 2, 2, STEEL, smooth=False)
    _screen_face(s, at(ex, ey, turn), mood)
    _nurse_arm(s, *near, STEEL)
    if f == 3:
        burst(s, 64, 42, 12, GOLD, 8)
    return finish(s)


# ---------------------------------------------------------------- Perfuseur

SERUM = [GREEN[0], GREEN[1], GREEN[1], GREEN[2], GREEN[3]]
GLASS = [NIGHT[1], NIGHT[2], NIGHT[3], STEEL[2], STEEL[4]]
PLASTIC = [GREEN[0], GREEN[1], GREEN[2], GREEN[3], WHITE]

# poche (x, y, angle, écrasement), niveau du sérum, pente, tentacules à seringue puis à compte-gouttes (chemins depuis le bas de
# la poche), aiguilles des manomètres, paupières (0 ouvertes, 1 furieuses), mortier (x, y, angle)
PERFUSEUR = [
    ((39, 28, 0, 1.0), 25, 0.05,
     ([(-15, 0), (-19, 7), (-15, 13), (-18, 19)], [(1, 0), (-3, 7), (1, 14), (-2, 20)], [(17, 0), (13, 6), (17, 12), (14, 18)]),
     ([(-7, 0), (-11, 5), (-8, 9), (-10, 13)], [(9, 0), (5, 5), (8, 9), (6, 13)]), (40, 60), 0, (0, -19, -6)),
    ((39, 30, 0, 0.93), 25, -0.07,
     ([(-15, 0), (-12, 6), (-17, 11), (-14, 16)], [(1, 0), (4, 6), (-1, 12), (2, 17)], [(17, 0), (20, 5), (15, 10), (18, 15)]),
     ([(-7, 0), (-4, 4), (-8, 8), (-6, 12)], [(9, 0), (12, 4), (8, 8), (10, 12)]), (75, 105), 0, (0, -20, 5)),
    ((26, 30, -14, 1.04), 25, 0.3,
     ([(16, -6), (26, -4), (27, -18), (34, -20)], [(11, -1), (21, 7), (27, 0), (34, -1)], [(3, 1), (9, 17), (21, 23), (33, 17)]),
     ([(-6, 2), (-10, 12), (-5, 22), (4, 26)], [(-13, 0), (-20, 9), (-19, 18), (-13, 25)]), (-20, -20), 1, (0, -20, -10)),
    ((31, 33, 16, 0.92), 37, -0.25,
     ([(-12, 0), (-21, -2), (-25, 6), (-22, 13)], [(1, 0), (5, 8), (1, 13), (5, 18)], [(16, 2), (23, 6), (25, 13), (31, 16)]),
     ([(-6, 0), (-12, 7), (-9, 13), (-13, 18)], [(9, 0), (14, 8), (13, 14), (19, 19)]), (-120, 230), 0, (15, -25, 24)),
]


def _syringe(s, x, y, deg):
    """Seringue graduée au bout d'un tentacule."""
    P = at(x, y, deg)
    line(s, WHITE, P(8, 0), P(16, 0))
    plate(s, [P(-3, -3), P(7, -3), P(9, -1), P(9, 1), P(7, 3), P(-3, 3)], [STEEL[2], STEEL[4], STEEL[5], WHITE], bevel=1.6)
    plate(s, [P(1, -2), P(7, -2), P(7, 2), P(1, 2)], PLASTIC[1:4], bevel=1, line=None)
    plate(s, [P(-5, -3.6), P(-3, -3.6), P(-3, 3.6), P(-5, 3.6)], SCRUB, bevel=1)


def _drip(s, x, y, deg):
    """Chambre compte-gouttes et raccord."""
    P = at(x, y, deg)
    tube(s, [P(-2, 0), P(4, 0)], 2.4, 2, [STEEL[2], STEEL[4], STEEL[5], WHITE], smooth=False)
    ball(s, *P(6.5, 0), 1.6, 1.6, PLASTIC[1:])


def _gauge(s, x, y, r, needle, lid):
    """Œil-manomètre : cadran, secteur rouge, aiguille pour pupille ; « lid » (-1, 0, 1) incline une paupière d'acier."""
    ball(s, x, y, r + 1.6, r + 1.6, STEEL)
    ball(s, x, y, r, r, [RED[2], RED[3], RED[3], WHITE] if lid else [STEEL[4], STEEL[5], WHITE], line=None)
    if not lid:
        tube(s, ellipse(x, y, r - 1, r - 1, 0, -50, 40), 0.9, 0.9, [RED[2]], smooth=False, line=None)
    a = math.radians(needle)
    tube(s, [(x, y), (x + math.cos(a) * (r - 1.2), y + math.sin(a) * (r - 1.2))], 1.8, 0.7, [INK], smooth=False, line=None)
    if lid:
        T = at(x, y, 24 * lid)
        plate(s, [T(-r - 1.5, -r - 1.6), T(r + 1.5, -r - 1.6), T(r + 1.5, -1.6), T(-r - 1.5, -1.6)], STEEL[1:5], bevel=2)


def _mortarboard(s, M, swing):
    """Mortier de jeune diplômé, gland doré."""
    plate(s, [M(-8, 0), M(8, 0), M(8, 5), M(-8, 5)], COAT, bevel=2)
    plate(s, [M(-15, -2), M(0, -6), M(15, -2), M(0, 3)], [NIGHT[1], NIGHT[2], NIGHT[3], NIGHT[4]], bevel=1.6)
    tube(s, [M(0, -2), M(10, 0), M(13, 5 + swing)], 0.9, 0.9, GOLD[1:], smooth=False)
    ball(s, *M(13, 7 + swing), 1.8, 2.6, GOLD)


def _serum_bag(s, B, level, slope):
    """Poche souple à moitié pleine : verre sombre, sérum lumineux, bulles, étiquette et graduations."""
    bell = [(-21, 10), (-21, -1), (-15, -12), (-6, -17.5), (6, -17.5), (15, -12), (21, -1), (21, 10), (13, 13), (0, 14), (-13, 13)]
    pts = [B(*q) for q in bell]
    x0 = B(0, 0)[0]
    surface = level + slope * (XX - x0)
    plate(s, pts, GLASS, bevel=14, smooth=True)
    plate(s, pts, SERUM, bevel=14, smooth=True, line=None, clip=YY > surface)
    for x in range(S):
        y = int(level + slope * (x + 0.5 - x0))
        if 0 < y < S - 1 and s.getpixel((x, y))[:3] in [c[:3] for c in SERUM]:
            put_px(s, x, y, GREEN[3])
    for i in range(7):
        h = hash2d(i, 19, 5)
        bx, by = B(-13 + h % 24, 2 + (h >> 6) % 8)
        dots(s, GREEN[3], (bx, by), *([(bx + 1, by)] if i % 2 else []))
    tube(s, [B(-16.5, 0), B(-13, -9), B(-7, -13)], 1.3, 0.8, [WHITE], line=None)
    for i in range(4):
        line(s, STEEL[5], B(-11, 10 - i * 4), B(-8 + (i % 2) * -1, 10 - i * 4))


def _infusion_arm(s, path, syringe):
    """Tentacule : tube de perfusion et son embout."""
    pts = spline(path)
    tube(s, pts, 1.7, 1.3, PLASTIC if syringe else dim(PLASTIC, 0.35), smooth=False)
    (ax, ay), (bx, by) = pts[-3], pts[-1]
    (_syringe if syringe else _drip)(s, bx, by, math.degrees(math.atan2(by - ay, bx - ax)))


def _leak(s, x, y):
    """Poche crevée : gerbe de sérum et gouttes qui retombent."""
    burst(s, x, y, 11, GREEN, 3)
    for dx, dy, r in ((8, -10, 1.8), (14, -11, 1.3), (19, -7, 1.6), (13, -3, 2), (20, 1, 1.2), (11, 7, 1.4)):
        ball(s, x + dx, y + dy, r, r * 1.2, PLASTIC[1:])


def _perfuseur(f):
    """Méduse à perfusion diplômée : tentacules au repos, puis trois seringues pointées."""
    (x, y, tilt, squash), level, slope, syringes, drips, needles, lid, (mx, my, mturn) = PERFUSEUR[f]
    s = _blank()
    pose = at(x, y, tilt)
    B = lambda u, v: pose(u, v * squash)
    for path in drips + syringes:
        _infusion_arm(s, [(x + u, y + 14 + v) for u, v in path], path in syringes)
    _serum_bag(s, B, level, slope)
    skirt = [(-22, 8), (-11, 11.5), (0, 13), (11, 11.5), (22, 8), (22, 13), (16, 18), (11, 14), (5, 19), (0, 16), (-5, 19), (-11, 14), (-16, 18), (-22, 13)]
    plate(s, [B(*q) for q in skirt], ENAMEL, bevel=2.5, dome=0.8)
    _gauge(s, *B(4, 1), 5.4, needles[0], lid)
    _gauge(s, *B(16, 0), 4.4, needles[1], -lid)
    _mortarboard(s, at(*pose(mx, my * squash), tilt + mturn), (0, 2, -3, 3)[f])
    if f == 3:
        _leak(s, *B(21, -3))
    gx, gy = B(0, 4)
    return finish(s, [(gx, gy, 30, GREEN[2], 60)])


# ---------------------------------------------------------------- Choriste

PORCELAIN = [VIOLET[2], VIOLET[3], VIOLET[4], CYAN[4], WHITE]
VELVET = [VIOLET[0], VIOLET[0], VIOLET[1], VIOLET[2], VIOLET[3]]
SURPLICE = [STEEL[2], STEEL[3], STEEL[4], STEEL[5], WHITE]

# tête (x, y, angle), bouche (rx, ry, amplitude de l'onde), yeux, mains (x, y, angle), partition (x, y, angle), ampleur et phase
# de la robe
CHORISTE = [
    ((40, 25, 0), (5.4, 2.6, 1.4), "clos", ((31, 55, -30), (54, 55, 30)), (43, 50, 0), 0.0, 0.0),
    ((40, 25, 0), (5.4, 4.4, 3.4), "clos", ((31, 54, -30), (54, 54, 30)), (43, 49, 0), 0.0, 1.6),
    ((36, 25, -12), (7, 8.6, 7.6), "ouverts", ((10, 33, -40), (56, 67, 120)), None, 1.0, 0.6),
    ((35, 26, -18), (6, 3, 2), "fendus", ((21, 51, -50), (52, 47, 40)), (63, 61, 50), 0.35, 2.6),
]


def _cable_robe(s, x, y, swell, phase):
    """Robe de câbles ; elle s'ouvre en éventail quand le chant monte."""
    n = 15
    for i in sorted(range(n), key=lambda i: -abs(i - 7)):
        u = i / (n - 1) * 2 - 1
        wave = math.sin(phase + i * 1.9) * 2.5
        rest = (x + u * 21 + wave, 73 + (hash2d(i, 23) % 5) - abs(u) * 3)
        a = math.radians(90 - u * 112)
        fan = (x + math.cos(a) * (33 if u < 0 else 37), y + 7 + math.sin(a) * 24)
        end = tuple(r + (g - r) * swell for r, g in zip(rest, fan))
        mid = (x + u * 15 - wave, (y + end[1]) / 2 + 4 + swell * 6)
        tones = (VELVET, SHEATH, [VIOLET[0], CYAN[0], CYAN[1], CYAN[2]])[i % 3]
        tube(s, [(x + u * 9, y), mid, end], 2.6, 1.3, tones, line=INK)
        ball(s, *end, 1.7, 1.7, CYAN[2:] if i % 2 else MAGENTA[2:])


def _ruff(s, H):
    """Fraise plissée d'enfant de chœur."""
    for i in (0, 8, 1, 7, 2, 6, 3, 5, 4):
        a = math.radians(180 - i * 22.5)
        ball(s, *H(math.cos(a) * 14 - 1, 15 + math.sin(a) * 4), 3.2, 3.6, SURPLICE, line=STEEL[1])


def _singing_mask(s, H, tilt, mouth, eyes):
    """Visage-écran tramé : paupières baissées, bouche en onde sonore, larme d'or."""
    scream = eyes == "ouverts"
    ball(s, *H(0, 0), 13.5, 17 if scream else 15.6, COAT, tilt)
    for tones, clip in ((PORCELAIN, True), (dim(PORCELAIN, 0.14), YY.astype(int) % 2 == 0)):
        ball(s, *H(1, 0.5), 11.4, 15 if scream else 13.6, tones, tilt, clip=clip, line=None)
    for ex in (-3.5, 6.5):
        if eyes == "clos":
            line(s, VIOLET[0], H(ex - 3, -3), H(ex - 1, -1.4), H(ex + 1, -1.4), H(ex + 3, -3))
            line(s, VIOLET[1], H(ex - 3, -7), H(ex, -8), H(ex + 2, -7.6))
        else:
            ball(s, *H(ex, -7 if scream else -4), 3, 4 if scream else 1.4, [INK], tilt, line=None)
            dots(s, WHITE if scream else RED[2], H(ex + 0.6, -7 if scream else -4))
    if not scream:
        line(s, VIOLET[2], H(2, -3), H(3, 1), H(1.6, 2))
    line(s, GOLD[2], H(-3.5, -1), H(-3.8, 3))
    dots(s, GOLD[3], H(-3.8, 4), H(-3.8, 5))
    rx, ry, amp = mouth
    ball(s, *H(2, 7), rx, ry, [INK], tilt, line=None)
    for i in range(0, int(rx * 2) - 1, 2):
        u = i - int(rx) + 1
        high = amp * (0.45 + 0.55 * abs(math.sin(i * 1.3 + amp))) * math.sqrt(max(0, 1 - (u / rx) ** 2))
        line(s, CYAN[2], H(2 + u, 7 - high), H(2 + u, 7 + high))
        line(s, CYAN[4], H(2 + u, 7 - high * 0.4), H(2 + u, 7 + high * 0.4))


def _hand(s, x, y, deg):
    """Main de porcelaine, doigts joints, au bout d'une manche blanche."""
    P = at(x, y, deg)
    plate(s, [P(-2.6, 3), P(-3, -2), P(-0.6, -7), P(1.4, -7), P(2.8, -2), P(2.6, 3)], PORCELAIN[1:], bevel=2)
    tube(s, [P(-3, 4), P(3, 4)], 2, 2, SURPLICE, smooth=False)


def _songbook(s, x, y, deg):
    """Partition lumineuse ouverte."""
    P = at(x, y, deg)
    plate(s, [P(-13, -1), P(0, 3), P(13, -1), P(12, 9), P(0, 13), P(-12, 9)], GOLD[:3], bevel=1.5)
    for side in (-1, 1):
        plate(s, [P(side * 12, -2), P(0, 2), P(0, 11), P(side * 11, 7)], [CYAN[2], CYAN[3], CYAN[4], WHITE], bevel=1.5, dome=0.2, lift=0.1)
        for j in range(3):
            line(s, CYAN[1], P(side * 9.5, 1 + j * 2.3), P(side * 2.5, 3.2 + j * 2.3))


def _choriste(f):
    """Choriste : cantique recueilli au repos, cri qui ouvre la robe en éventail à l'attaque."""
    (x, y, tilt), mouth, eyes, hands, book, swell, phase = CHORISTE[f]
    s = _blank()
    H = at(x, y, tilt)
    halo = H(-3, -1)
    tube(s, ellipse(*halo, 18.5, 18.5, tilt), 1.3, 1.3, GOLD, smooth=False)
    for i in range(12):
        R = at(*halo, tilt + i * 30)
        line(s, GOLD[3], R(18, 0), R(22 if i % 3 == 0 else 20, 0))
    nx, ny = H(-1, 14)
    _cable_robe(s, nx, ny + 6, swell, phase)
    for (hx, hy, _), side in zip(hands, (-1, 1)):
        tube(s, [(nx + side * 9, ny + 6), ((nx + hx) / 2 + side * 7, (ny + hy) / 2 + 6), (hx, hy + 5)], 4, 3, VELVET)
    plate(s, [(nx - 14, ny + 14), (nx - 8, ny + 2), (nx + 9, ny + 2), (nx + 15, ny + 14), (nx + 6, ny + 12), (nx, ny + 17), (nx - 7, ny + 12)],
          SURPLICE, bevel=4)
    if book:
        _songbook(s, *book)
    for hand in hands:
        _hand(s, *hand)
    ball(s, *H(-2, -1), 16, 18, VELVET, tilt)
    _ruff(s, H)
    _singing_mask(s, H, tilt, mouth, eyes)
    if eyes == "fendus":
        crack = [H(4, -16), H(1, -9), H(5, -4), H(0, 2), H(3, 8), H(-1, 15)]
        line(s, INK, *[(u + 1, v) for u, v in crack])
        line(s, WHITE, *crack)
    out = finish(s, [(*H(1, 3), 26, CYAN[2], 50)])
    if f == 2:
        for r, tone in ((20, CYAN[4]), (26, CYAN[2]), (32, VIOLET[2]), (37, MAGENTA[2])):
            tube(out, ellipse(*H(2, 7), r, r, 0, -34, 34), 1.2, 1.2, [tone], smooth=False, line=None)
    return fringes(out) if f < 3 else slices(out, 7, 5)


# ---------------------------------------------------------------- Pare-feu

IRON = [NIGHT[0], STEEL[0], STEEL[1], STEEL[2], STEEL[3], STEEL[4]]
FIRE = (ORANGE[1], ORANGE[2], GOLD[3])
WHITE_FIRE = (GOLD[2], GOLD[4], WHITE)
SHIELD = [(-12, -21), (0, -24), (12, -21), (12, 2), (7, 15), (0, 22), (-7, 15), (-12, 2)]

# bassin (x, y, angle), pieds (x), bras au bouclier (coude, main), poing libre (coude, main), bouclier (x, y, angle, taille),
# feu, phase, voyants
PAREFEU = [
    ((31, 60, 0), (21, 42), ((54, 46), (60, 47)), ((8, 44), (10, 57)), (64, 49, 0, 1.0), FIRE, 0.0, (GREEN, CYAN, GOLD)),
    ((31, 61, 0), (21, 42), ((54, 47), (60, 48)), ((8, 45), (10, 58)), (64, 50, 0, 1.0), FIRE, 2.1, (CYAN, GREEN, GOLD)),
    ((26, 61, 10), (12, 41), ((50, 47), (57, 45)), ((9, 31), (11, 21)), (59, 48, 8, 1.13), WHITE_FIRE, 4.0, (RED, ORANGE, RED)),
    ((33, 62, -13), (24, 44), ((48, 32), (56, 26)), ((10, 50), (13, 60)), (65, 51, 20, 1.0), FIRE, 5.2, (RED, NIGHT, RED)),
]


def flames(img, roots, high, wide, phase, tones):
    """Langues de feu : de chaque racine (x, y, penchant), de la braise au cœur."""
    for k, tone in zip((1.0, 0.68, 0.36), tones):
        for i, (x, y, lean) in enumerate(roots):
            h = high * k * (0.72 + 0.28 * math.sin(phase * 2 + i * 2.3))
            sway = math.sin(phase + i * 1.7) * 1.8
            tube(img, [(x, y), (x + sway + lean * 0.25 * k, y - h * 0.5), (x - sway * 0.5 + lean * k, y - h)], wide * k, 0.4, [tone], line=None)


def _bricks(s, P, col):
    """Appareil de briques de l'écu : c'est un mur."""
    for j in range(6):
        v = -18 + j * 6
        half = 10 if v < 4 else 10 - (v - 2) * 0.55
        line(s, col, P(-half, v), P(half, v))
        for u in (-8, 0, 8) if j % 2 else (-4, 4):
            if abs(u) < half - 1:
                line(s, col, P(u, v), P(u, v + 5))


def _holo_shield(x, y, deg, size, tones, phase):
    """Écu holographique en briques de feu, frappé d'un sens interdit : la seule réponse du pare-feu."""
    s = _blank()
    P = at(x, y, deg, size)
    edge = spline([P(*q) for q in SHIELD], True, 4)
    calm = tones is FIRE
    flames(s, [(*P(u, -20 + abs(u) * 0.2), u * 0.3) for u in (-10, -5, 0, 5, 10)] + [(*P(u, v), u * 0.45) for u in (-9, 9) for v in (-6, 6)],
           14 * size, 4 * size, phase, tones)
    plate(s, edge, [tones[0]], line=None)
    plate(s, [P(u * 0.84, v * 0.86) for u, v in SHIELD], [ORANGE[0], ORANGE[1]] if calm else [GOLD[2], GOLD[3]], bevel=5, smooth=True, line=None)
    _bricks(s, P, ORANGE[0] if calm else ORANGE[2])
    tube(s, edge + edge[:1], 1.1, 1.1, tones[1:], smooth=False, line=None)
    ball(s, *P(0, -3), 8.4 * size, 8.4 * size, [WHITE], line=None)
    ball(s, *P(0, -3), 7.2 * size, 7.2 * size, [RED[1], RED[2], RED[2]], line=None)
    plate(s, [P(-5, -4.8), P(5, -4.8), P(5, -1.4), P(-5, -1.4)], [WHITE], line=None)
    return s


def _shattered(holo, seed):
    """Hologramme brisé : carreaux projetés loin du centre, un sur cinq éteint."""
    px, out = np.asarray(holo), np.zeros((S, S, 4), np.uint8)
    for y in range(0, S, 5):
        for x in range(0, S, 5):
            h = hash2d(x, y, seed)
            part = px[y:y + 5, x:x + 5]
            tx, ty = x + h % 9 - 3, y + (y - 46) // 4 + (h >> 5) % 7 - 3
            if h % 5 and part.any() and tx < S - 6 and 1 <= ty < S - 7:
                out[ty:ty + 5, tx:tx + 5] = part
    return Image.fromarray(out)


def _rack(s, B, leds):
    """Torse en baie de serveurs : façade à quatre tiroirs, voyants et grilles."""
    plate(s, [B(-17, -33), B(17, -33), B(20, -28), B(18, 1), B(-16, 1), B(-19, -28)], IRON, bevel=5, dome=0.7, neon=ORANGE[1])
    plate(s, [B(-11, -27), B(14, -27), B(14, -3), B(-11, -3)], [INK, NIGHT[0], NIGHT[1]], bevel=1.5)
    for row in range(4):
        y = -25.4 + row * 5.8
        plate(s, [B(-10, y), B(13, y), B(13, y + 4.4), B(-10, y + 4.4)], [NIGHT[1], NIGHT[2], STEEL[1]], bevel=1.2, dome=0.6, line=None)
        tube(s, [B(-7, y + 2.2), B(0, y + 2.2)], 0.8, 0.8, [INK], smooth=False, line=None)
        for i in range(3):
            tones = leds[(row + i) % 3]
            tube(s, [B(4 + i * 3.2, y + 2.2), B(5 + i * 3.2, y + 2.2)], 0.8, 0.8, [tones[2]], smooth=False, line=None)


def _greathelm(s, B, burning, tones, phase):
    """Heaume trapu à fente en croix, cimier de flammes rabattu par le vent."""
    flames(s, [(*B(u, -47), -5) for u in (-7, -3, 1, 5, 8)], 12, 3.6, phase, tones)
    plate(s, [B(-10, -31), B(-11, -44), B(-7, -50), B(6, -50), B(11, -44), B(11, -31)], IRON, bevel=5, dome=0.8, neon=ORANGE[1])
    plate(s, [B(-2, -45), B(12, -45), B(12, -39 if burning else -41), B(-2, -39 if burning else -41)], [INK], bevel=1, line=None)
    plate(s, [B(4, -43), B(8, -43), B(8, -34), B(4, -34)], [INK], bevel=1, line=None)
    line(s, GOLD[2], B(5.5, -42), B(5.5, -36))
    line(s, GOLD[4] if burning else GOLD[3], B(0, -43), B(10, -43))
    line(s, GOLD[2], B(1, -42), B(9, -42))
    for u in (-3, 0):
        dots(s, INK, B(u, -37), B(u, -35))
    plate(s, [B(-13, -33), B(13, -33), B(14, -29), B(-14, -29)], IRON, bevel=2)
    line(s, GOLD[2], B(-12, -30), B(12, -30))


def _cut_cord(s, x, y):
    """Câble réseau sectionné, pendu au poing : connexion refusée."""
    tube(s, [(x, y), (x - 3, y + 8), (x + 1, y + 13)], 1.3, 1.3, CYAN[:4])
    plate(s, [(x - 1, y + 12), (x + 4, y + 12), (x + 4, y + 17), (x - 1, y + 17)], [STEEL[2], STEEL[4], STEEL[5]], bevel=1.2)
    dots(s, GOLD[2], (x, y + 16), (x + 2, y + 16))


def _gauntlet(s, shoulder, elbow, hand):
    """Bras blindé : épaulière, avant-bras, poing."""
    tube(s, [shoulder, elbow], 5, 4, IRON[:5], smooth=False)
    tube(s, [elbow, hand], 4, 5, IRON, smooth=False)
    ball(s, *shoulder, 8, 7.4, IRON)
    ball(s, *hand, 5.4, 5.2, IRON)
    x, y = hand
    for i in range(3):
        line(s, INK, (x - 1 + i * 2, y + 1), (x - 1 + i * 2, y + 4))


def _firelight(img, x, y):
    """Lueur de l'écu sur l'armure : trois paliers tramés, sans toucher aux noirs."""
    px = np.asarray(img).copy()
    far = np.hypot(XX - x, YY - y) + 5 * ((XX + YY) % 2)
    for r in (36, 27, 18):
        near = (far < r) & (px[..., 3] > 200) & (px[..., :3].max(2) > 60)
        px[near, :3] = px[near, :3] * 0.86 + np.array(ORANGE[2][:3]) * 0.14
    return Image.fromarray(px)


def _parefeu(f):
    """Pare-feu : garde derrière son écu, feu blanc au poing pour frapper, écu en miettes quand il encaisse."""
    (x, y, tilt), feet, near, far, shield, tones, phase, leds = PAREFEU[f]
    s = _blank()
    B = at(x, y, tilt)
    for foot, hip, iron in ((feet[0], -9, dim(IRON, 0.3)), (feet[1], 9, IRON)):
        tube(s, [B(hip, 0), (foot, 70)], 6, 6, iron, smooth=False)
        plate(s, [(foot - 7, 70), (foot + 5, 69), (foot + 11, 73), (foot + 11, 77), (foot - 8, 77)], iron, bevel=3)
    if f == 2:
        flames(s, [(far[1][0] + u, far[1][1] - 2, -2) for u in (-4, 0, 4)], 12, 3.4, phase, tones)
    else:
        _cut_cord(s, *far[1])
    _gauntlet(s, B(-17, -26), *far)
    _rack(s, B, leds)
    _greathelm(s, B, f == 2, tones, phase)
    _gauntlet(s, B(18, -26), *near)
    s = finish(_firelight(s, *shield[:2]), [(*shield[:2], 30, ORANGE[1], 70)])
    holo = scanlines(fringes(_holo_shield(*shield, tones, phase)), 0.1, 205)
    s.alpha_composite(_shattered(holo, 3) if f == 3 else holo)
    if f == 3:
        burst(s, 58, 42, 10, GOLD, 5)
    return s


# ---------------------------------------------------------------- Molosse

CARBON = [INK, NIGHT[0], NIGHT[1], NIGHT[2], STEEL[1]]

# croupe, poitrail, tête (x, y, angle), mâchoire, oreilles, pattes (articulations : avant lointaine, arrière lointaine, arrière
# proche, avant proche), queue, lumière de la visière
MOLOSSE = [
    ((24, 62), (45, 43), (54, 22, 0), 0, 0,
     ([(50, 46), (55, 60), (56, 73)], [(28, 64), (36, 70), (34, 74)], [(25, 62), (34, 66), (31, 74)], [(46, 48), (49, 61), (49, 74)]),
     [(17, 69), (9, 74), (4, 66), (5, 56)], GOLD),
    ((24, 62), (45, 44), (54, 24, 3), 0, 8,
     ([(50, 47), (55, 61), (56, 73)], [(28, 64), (36, 70), (34, 74)], [(25, 62), (34, 66), (31, 74)], [(46, 49), (49, 61), (49, 74)]),
     [(17, 69), (8, 73), (6, 64), (10, 55)], GOLD),
    ((20, 50), (40, 38), (49, 22, -14), 46, -48,
     ([(44, 42), (57, 55), (69, 56)], [(18, 52), (15, 64), (7, 69)], [(22, 52), (25, 65), (15, 74)], [(38, 44), (49, 60), (61, 66)]),
     [(14, 44), (7, 36), (4, 24)], RED),
    ((25, 60), (37, 41), (40, 22, -30), 20, -34,
     ([(41, 43), (53, 51), (60, 58)], [(28, 62), (38, 69), (36, 74)], [(25, 62), (33, 67), (28, 74)], [(36, 47), (46, 58), (51, 69)]),
     [(17, 66), (9, 62), (9, 50), (4, 44)], MAGENTA),
]


def _dog_leg(s, joints, tones, plates):
    """Patte de carbone, tibia capoté, rotule dorée, pied à trois griffes."""
    _, knee, foot = joints
    tube(s, joints, 4.2, 2.4, tones, smooth=False)
    tube(s, [knee, (foot[0] + (knee[0] - foot[0]) * 0.25, foot[1] + (knee[1] - foot[1]) * 0.25)], 3.4, 2.8, plates, smooth=False)
    ball(s, *knee, 2.8, 2.8, GOLD if plates is ENAMEL else dim(GOLD))
    x, y = foot
    plate(s, [(x - 4, y - 1), (x, y - 3), (x + 5, y - 1), (x + 7, y + 3), (x - 4, y + 3)], plates, bevel=2)
    line(s, plates[0], (x + 2, y + 1), (x + 2, y + 2))
    line(s, plates[0], (x + 4, y + 1), (x + 4, y + 2))


def _dog_torso(s, rump, chest):
    """Échine de carbone, écailles dorsales et plastron émaillés, croupe frappée du soleil HELIA."""
    (rx, ry), (cx, cy) = rump, chest
    deg = math.degrees(math.atan2(cy - ry, cx - rx))
    tube(s, [rump, chest], 9, 11, CARBON, smooth=False)
    for k in (0.08, 0.36, 0.64, 0.92):
        P = at(rx + (cx - rx) * k, ry + (cy - ry) * k, deg)
        plate(s, [P(-6, -4), P(-5, -10 - k), P(4, -12 - k), P(8, -7), P(6, -2), P(-1, -1)], ENAMEL, bevel=4, smooth=True)
    ball(s, cx + 3, cy + 2, 9.5, 12, ENAMEL, deg + 60)
    ball(s, rx, ry, 10.5, 11, ENAMEL)
    helia(s, int(rx - 3), int(ry - 5), 3)


def _dog_ear(s, H, deg, x, tones):
    """Oreille taillée en pointe, liseré d'or."""
    E = at(*H(x, -6), deg)
    plate(s, [E(-4, 1), E(-4, -14), E(5, -1)], tones, bevel=2.5)
    line(s, tones[0] if x > 0 else GOLD[2], E(-2, -2), E(-3, -9))


def _dog_jaws(s, H, J, gape):
    """Mâchoire d'acier poli ; grande ouverte, elle montre le petit soleil qui lui sert de cœur."""
    if gape > 15:
        plate(s, [H(-2, 2), H(20, 3), J(18, 0), J(-1, 3)], [INK, RED[0]], bevel=4)
    if gape > 30:
        ball(s, *H(8, 9), 5.4, 5.4, [ORANGE[2], GOLD[2], GOLD[3], WHITE], line=None, lift=0.3)
    plate(s, [J(-4, -2), J(4, 0), J(17, -1), J(20, 1), J(17, 5), J(3, 6), J(-4, 4)], STEEL, bevel=2.5)
    if gape:
        for x, high in ((8, 4), (13, 5), (18, 7)):
            plate(s, [J(x - 2, 0.5), J(x + 1.6, 0.5), J(x + 0.4, -high)], [STEEL[5], WHITE], bevel=1.2)
            plate(s, [H(x - 1.4, 3.5), H(x + 2.4, 3.5), H(x + 0.8, 4.5 + high)], [STEEL[5], WHITE], bevel=1.2)


def _dog_head(s, H, tilt, gape, ears, light):
    """Tête sans yeux : une visière, deux oreilles, un museau verni."""
    _dog_ear(s, H, tilt + ears, 4, dim(ENAMEL))
    _dog_jaws(s, H, at(*H(0, 5), tilt + gape), gape)
    skull = [(-9, 1), (-8, -6), (-1, -10), (7, -8), (13, -4), (20, -2), (22, 1), (20, 5), (6, 6), (-5, 6)]
    plate(s, [H(*q) for q in skull], ENAMEL, bevel=6, smooth=True)
    plate(s, [H(-1, -6.4), H(7, -6.4), H(15, -2.4), H(13, 0.6), H(6, -0.6), H(-1, -0.8)], [INK, NIGHT[0]], bevel=1.5)
    for v in (0, 1):
        line(s, light[2], H(0.5, -4.4 + v), H(6, -4 + v), H(11.6, -1.8 + v))
    line(s, light[3], H(3, -4), H(7, -3.4))
    plate(s, [H(19, -2), H(22, -1), H(22, 2), H(19, 1)], CARBON, bevel=1.4)
    line(s, GOLD[2], H(3, 4), H(18, 3.4))
    _dog_ear(s, H, tilt + ears, -5, ENAMEL)


def _porcelain_shards(s, H, rump):
    """Émail fêlé : lézardes sur le crâne et la croupe, éclats qui volent."""
    x, y = rump
    line(s, INK, H(-6, -8), H(-3, -4), H(-6, 0), H(-2, 4))
    line(s, INK, (x - 9, y + 2), (x - 5, y + 3), (x - 4, y + 7), (x, y + 8))
    burst(s, 59, 38, 12, GOLD, 2)
    for px, py, deg in ((70, 22, 20), (73, 46, 70), (62, 14, -30), (69, 58, 140)):
        P = at(px, py, deg)
        plate(s, [P(-3, -2), P(3, -1), P(0, 3)], ENAMEL[2:], bevel=1.5)


def _molosse(f):
    """Molosse de porcelaine : assis, immobile ; puis tout en crocs."""
    rump, chest, (hx, hy, tilt), gape, ears, legs, tail, light = MOLOSSE[f]
    s = _blank()
    H = at(hx, hy, tilt)
    tube(s, tail, 2, 1, CARBON)
    ball(s, *tail[-1], 2.2, 2.2, light)
    _dog_leg(s, legs[0], dim(CARBON, 0.3), dim(ENAMEL))
    _dog_leg(s, legs[1], dim(CARBON, 0.3), dim(ENAMEL))
    _dog_torso(s, rump, chest)
    _dog_leg(s, legs[2], CARBON, ENAMEL)
    _dog_leg(s, legs[3], CARBON, ENAMEL)
    ball(s, *legs[3][0], 6.5, 7.5, ENAMEL)
    neck = [(chest[0] + 1, chest[1] - 5), H(-5, 4)]
    tube(s, neck, 7, 6, CARBON, smooth=False)
    mx, my = (neck[0][0] + neck[1][0]) / 2, (neck[0][1] + neck[1][1]) / 2
    turn = math.degrees(math.atan2(neck[1][1] - neck[0][1], neck[1][0] - neck[0][0])) + 90
    tube(s, ellipse(mx, my, 6.6, 2.6, turn, 0, 180), 1.6, 1.6, GOLD, smooth=False)
    _dog_head(s, H, tilt, gape, ears, light)
    if f == 3:
        _porcelain_shards(s, H, rump)
    out = finish(s, [(*H(8, -3), 10, light[2], 110)] + ([(*H(12, 9), 14, GOLD[2], 120)] if f == 2 else []))
    if f == 2:
        flare(out, *H(7, -3), 14, RED)
    return out


# ---------------------------------------------------------------- Séraphin

LIGHT = [GOLD[2], GOLD[3], GOLD[4], GOLD[4], WHITE]

# œil (x, y), regard (dx, dy), iris, arcs d'anneaux passant derrière puis devant l'œil (dx, dy, rx, ry, angle, début, fin), ailes
# (dx, dy, angle de la première plume, de la dernière, longueurs, plumes), auréole (x, y, angle), panneau (x, y, angle)
SERAPHIN = [
    ((40, 37), (3.5, 0), GOLD,
     ([(0, 0, 25, 12, -20, 180, 360), (0, 0, 24, 13, 26, 180, 360)], [(0, 0, 25, 12, -20, 0, 180), (0, 0, 24, 13, 26, 0, 180)]),
     ((-7, -5, 192, 246, 30, 33, 6), (7, -5, -12, -66, 28, 31, 6), (-7, 5, 172, 128, 30, 24, 6), (7, 5, 8, 52, 28, 23, 6)),
     (40, 10, 0), (40, 66, 0)),
    ((40, 38), (4, 1), GOLD,
     ([(0, 0, 25, 14, -8, 180, 360), (0, 0, 24, 11, 38, 180, 360)], [(0, 0, 25, 14, -8, 0, 180), (0, 0, 24, 11, 38, 0, 180)]),
     ((-7, -5, 184, 236, 31, 32, 6), (7, -5, -4, -56, 29, 30, 6), (-7, 5, 162, 116, 29, 23, 6), (7, 5, 18, 64, 27, 22, 6)),
     (40, 12, 4), (40, 68, 5)),
    ((26, 41), (5, 0), RED,
     ([(12, 0, 7, 25, 0, 90, 270), (22, 0, 5.4, 19, 0, 90, 270), (31, 0, 3.8, 13, 0, 90, 270)],
      [(12, 0, 7, 25, 0, -90, 90), (22, 0, 5.4, 19, 0, -90, 90), (31, 0, 3.8, 13, 0, -90, 90)]),
     ((-3, -7, 198, 262, 22, 31, 7), (3, -8, 262, 292, 30, 25, 4), (-3, 7, 162, 98, 22, 30, 7), (3, 8, 98, 70, 30, 24, 4)),
     (22, 11, -10), None),
    ((35, 38), (1, -2), RED,
     ([(-4, -2, 25, 12, 40, 190, 300), (4, 0, 24, 11, -50, 230, 340)], [(-5, 4, 25, 12, 52, 20, 110), (12, 2, 22, 10, -34, 30, 130)]),
     ((-7, -5, 176, 226, 27, 30, 4), (7, -5, -34, -80, 20, 27, 3), (-7, 5, 150, 112, 27, 20, 4), (7, 5, 42, 76, 24, 18, 2)),
     (52, 10, 38), (60, 66, 38)),
]


def _feather(s, x, y, deg, reach):
    """Plume de lumière dure."""
    P = at(x, y, deg)
    plate(s, [P(3, -1.6), P(reach * 0.6, -3.4), P(reach, 0.6), P(reach * 0.6, 2.6), P(3, 1.6)], LIGHT, bevel=2.2, dome=0.7, line=GOLD[2])


def _light_wing(s, x, y, first, last, l0, l1, n):
    """Aile : plumes effilées en éventail."""
    for i in range(n):
        k = i / (n - 1)
        _feather(s, x, y, first + (last - first) * k, l0 + (l1 - l0) * k)


def _ring_arc(s, cx, cy, dx, dy, rx, ry, deg, start, end):
    """Arc d'anneau d'or constellé de petits yeux."""
    pts = ellipse(cx + dx, cy + dy, rx, ry, deg, start, end)
    tube(s, pts, 1.5, 1.5, GOLD, smooth=False)
    for x, y in pts[2::5]:
        ball(s, x, y, 1.7, 1.7, [CYAN[3], WHITE])


def _great_eye(s, x, y, gaze, iris):
    """Globe d'émail à l'iris immense, paupières en obturateur."""
    ball(s, x, y, 12, 12, ENAMEL)
    gx, gy = x + gaze[0], y + gaze[1]
    ball(s, gx, gy, 7.6, 7.8, iris[:4], line=GOLD[0])
    for i in range(10):
        R = at(gx, gy, i * 36)
        line(s, iris[1], R(4.5, 0), R(6.4, 0))
    ball(s, gx + 0.6, gy, 3.8, 4.2, [INK], line=None)
    ball(s, gx + 1, gy, 1.5, 1.7, [WHITE], line=None)
    dots(s, WHITE, (gx - 3, gy - 4), (gx - 2, gy - 4), (gx - 3, gy - 3))


def _exit_sign(s, x, y, deg):
    """Panneau d'issue de secours suspendu : « ceci est une évacuation »."""
    P = at(x, y, deg)
    for side in (-6, 6):
        line(s, STEEL[3], P(side, -5), P(side * 0.7, -13))
    plate(s, [P(-10, -5), P(10, -5), P(10, 6), P(-10, 6)], [GREEN[0], GREEN[1], GREEN[1], GREEN[2]], bevel=1.5)
    for u, v in ((-4, -3), (-5, -1), (-4, -1), (-3, -1), (-6, 0), (-4, 0), (-2, 0), (-4, 1), (-5, 2), (-3, 2), (-6, 3), (-2, 3)):
        dots(s, WHITE, P(u + 0.5, v + 0.5))
    for u, v in ((1, 0), (2, 0), (3, 0), (4, 0), (5, 0), (6, 0), (4, -2), (5, -1), (5, 1), (4, 2)):
        dots(s, WHITE, P(u + 0.5, v + 0.5))


def _judgement(s, x, y):
    """Rayon qui enfile les anneaux et s'accumule en étoile."""
    for r, tone in ((2.6, GOLD[2]), (1.8, GOLD[4]), (0.9, WHITE)):
        tube(s, [(x, y), (71, y)], r, r, [tone], smooth=False, line=None)
    burst(s, 69, y, 10, GOLD, 1)


def _torn(s, x, y):
    """Œil fêlé, plumes arrachées, étincelles."""
    crack = [(x - 7, y - 10), (x - 5, y - 6), (x - 9, y - 2), (x - 5, y + 2), (x - 8, y + 7)]
    line(s, INK, *crack)
    line(s, INK, crack[2], (x - 1, y + 1))
    burst(s, x + 17, y - 2, 11, GOLD, 3)
    debris(s, x + 17, y - 2, 9, 20, [GOLD[3], WHITE, GOLD[4]], 8)


def _seraphin(f):
    """Séraphin : œil, anneaux et ailes ; les anneaux s'alignent en canon quand il juge."""
    (x, y), gaze, iris, (behind, before), wings, (hx, hy, turn), sign = SERAPHIN[f]
    back = _blank()
    for dx, dy, *fan in wings:
        _light_wing(back, x + dx, y + dy, *fan)
    if f == 3:
        for plume in ((66, 20, 64, 13), (11, 60, 118, 13), (24, 66, 70, 11)):
            _feather(back, *plume)
    back = add_outline(back, GOLD[1])
    s = _blank()
    if sign:
        _exit_sign(s, *sign)
    for arc in behind:
        _ring_arc(s, x, y, *arc)
    tube(s, ellipse(hx, hy, 10, 2.8, turn), 1.3, 1.3, GOLD[1:], smooth=False)
    _great_eye(s, x, y, gaze, iris)
    if f == 2:
        _judgement(s, x + 6, y)
    for arc in before:
        _ring_arc(s, x, y, *arc)
    if f == 3:
        _torn(s, x, y)
    back.alpha_composite(finish(s))
    star = [(69, y, 16, GOLD[3], 170)] if f == 2 else []
    return halos(back, *star, (x, y, 38, GOLD[2], 70))


ENEMIES = {
    "drone": _drone, "rat": _rat, "pub": _pub, "huissier": _huissier, "usager": _usager, "cables": _cables,
    "brancard": _brancard, "perfuseur": _perfuseur, "choriste": _choriste,
    "parefeu": _parefeu, "molosse": _molosse, "seraphin": _seraphin,
}


def _framed(name, f):
    """Dessine une image et refuse tout pixel visible au bord : le moteur y ajoute un liseré d'un pixel."""
    img = ENEMIES[name](f)
    ink = np.asarray(img)[..., 3] > 8
    assert not (ink[[0, -1]].any() or ink[:, [0, -1]].any()), f"{name}, image {f} : dessin coupé"
    return img


def build_all(root: str) -> None:
    """Écrit assets/enemies/enemy_<id>.png pour les douze ennemis ordinaires."""
    out = os.path.join(root, "assets", "enemies")
    os.makedirs(out, exist_ok=True)
    for name in ENEMIES:
        strip([_framed(name, f) for f in range(4)], S, S).save(os.path.join(out, f"enemy_{name}.png"))


if __name__ == "__main__":
    build_all(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
