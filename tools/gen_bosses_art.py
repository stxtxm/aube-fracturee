"""Boss : cinq machines et spectres, plus Nocturne ; bandes de 4 images 128×128 (repos, repos, attaque, touché), tournés vers la droite."""

import math
import os

import numpy as np
from PIL import Image, ImageDraw

from art_common import (
    CYAN, GOLD, GREEN, INK, MAGENTA, NIGHT, ORANGE, RED, RUST, STEEL, VIOLET, WHITE,
    add_outline, draw_line_px, fill_ellipse, fill_rect, glow_on_empty, hash2d, lerp_color, put_px, ramp, rgba, strip, tint_near,
)

NW = 128
KEY = (-0.50, -0.64, 0.58)  # direction de la lumière principale, en haut à gauche
YY, XX = np.mgrid[0:NW, 0:NW] + 0.5


# ---------------------------------------------------------------- Volumes éclairés

def blank():
    """Image vide."""
    return Image.new("RGBA", (NW, NW), (0, 0, 0, 0))


def _grow(mask):
    """Masque dilaté d'un pixel."""
    p = np.pad(mask, 1)
    return p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]


def _slide(mask, dx, dy):
    """Masque décalé, sans repli d'un bord à l'autre."""
    out = np.zeros_like(mask)
    h, w = mask.shape
    out[max(dy, 0):h + min(dy, 0), max(dx, 0):w + min(dx, 0)] = mask[max(-dy, 0):h + min(-dy, 0), max(-dx, 0):w + min(-dx, 0)]
    return out


def _tidy(idx, mask):
    """Efface les pixels isolés : un ton sans voisin identique prend celui du voisin le plus clair."""
    p = np.pad(np.where(mask, idx, -1), 1, constant_values=-1)
    near = np.stack([p[1:-1, :-2], p[:-2, 1:-1], p[1:-1, 2:], p[2:, 1:-1]])
    lone = mask & ~(near == idx).any(0) & (near.max(0) >= 0)
    return np.where(lone, near.max(0), idx)


class Window:
    """Fenêtre de calcul autour d'une forme : coordonnées des centres de pixels et collage dans l'image."""

    def __init__(self, xs, ys, margin):
        self.x0, self.x1 = (int(np.clip(v, 0, NW)) for v in (np.min(xs) - margin, np.max(xs) + margin + 1))
        self.y0, self.y1 = (int(np.clip(v, 0, NW)) for v in (np.min(ys) - margin, np.max(ys) + margin + 1))
        self.y, self.x = np.mgrid[self.y0:self.y1, self.x0:self.x1] + 0.5

    def lay(self, img, mask, normal, tones, line=INK, lift=0.0, rim=None, drop=None, clip=None, mat=None, t=0.0):
        """Pose un volume : tons francs selon la normale, liseré « rim » à contre-jour, ombre « drop » (dx, dy, force[, teinte])
        et trait sur ce qu'il recouvre.
        « tones » peut empiler plusieurs rampes ; « mat(x, y, t) » choisit alors la rampe de chaque pixel."""
        if clip is not None:
            mask = mask & clip[self.y0:self.y1, self.x0:self.x1]
        if not mask.any():
            return
        box = (self.x0, self.y0, self.x1, self.y1)
        px = np.array(img.crop(box))
        solid = px[..., 3] > 120
        if drop:
            dx, dy, k, *tint = drop
            shade = _slide(mask, dx, dy) & ~mask & solid
            px[shade, :3] = px[shade, :3] * (1 - k) + np.array((tint or [NIGHT[1]])[0][:3]) * k
        if line:
            px[_grow(mask) & ~mask & solid] = line
        lum = sum(n * k for n, k in zip(normal, KEY)) + lift
        table = np.array(tones, np.uint8)
        idx = np.clip((lum + 0.33) / 1.55 * table.shape[-2], 0, table.shape[-2] - 1).astype(int)
        idx = _tidy(idx, mask)[mask]
        px[mask] = table[np.broadcast_to(mat(self.x, self.y, t), mask.shape)[mask], idx] if mat else table[idx]
        if rim:
            px[mask & _grow(~mask) & (normal[0] + 0.4 * normal[1] > 0.5)] = rim
        img.paste(Image.fromarray(px), box)


def ball(img, cx, cy, rx, ry, tones, deg=0.0, **k):
    """Ellipsoïde plein."""
    r = max(rx, ry)
    w = Window((cx - r, cx + r), (cy - r, cy + r), 7)
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    u, v = ((w.x - cx) * c + (w.y - cy) * s) / rx, ((w.y - cy) * c - (w.x - cx) * s) / ry
    d2 = u * u + v * v
    w.lay(img, d2 <= 1.0, (u * c - v * s, u * s + v * c, np.sqrt(np.clip(1.0 - d2, 0, 1))), tones, **k)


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


def tube(img, pts, radii, tones, smooth=True, **k):
    """Tuyau, membre ou câble le long d'une courbe ; « radii » : un rayon ou une suite de rayons du début à la fin."""
    path = np.array(spline(pts) if smooth else pts, float)
    gaps = np.hypot(*np.diff(path, axis=0).T)
    along = np.concatenate([[0], np.cumsum(gaps)])
    radii = np.atleast_1d(np.array(radii, float))
    n = 2 + int(along[-1] / 0.4)
    t = np.linspace(0, along[-1], n)
    x, y = np.interp(t, along, path[:, 0]), np.interp(t, along, path[:, 1])
    r = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(radii)), radii)
    w = Window(x, y, radii.max() + 7)
    dx, dy = w.x[..., None] - x, w.y[..., None] - y
    near = np.argmin(np.hypot(dx, dy) - r, axis=2)[..., None]
    u = np.take_along_axis(dx, near, 2)[..., 0] / r[near[..., 0]]
    v = np.take_along_axis(dy, near, 2)[..., 0] / r[near[..., 0]]
    d2 = u * u + v * v
    w.lay(img, d2 <= 1.0, (u, v, np.sqrt(np.clip(1.0 - d2, 0, 1))), tones, t=near[..., 0] / (n - 1), **k)


def lathe(img, p0, p1, profile, tones, **k):
    """Pièce tournée d'axe p0→p1 ; « profile » : couples (position de 0 à 1, rayon)."""
    (x0, y0), (x1, y1) = p0, p1
    length = math.hypot(x1 - x0, y1 - y0)
    ax, ay = (x1 - x0) / length, (y1 - y0) / length
    ts, rs = np.array(profile, float).T
    w = Window((x0, x1), (y0, y1), rs.max() + 7)
    t = ((w.x - x0) * ax + (w.y - y0) * ay) / length
    side = (w.y - y0) * ax - (w.x - x0) * ay
    r = np.interp(t, ts, rs)
    u = side / np.maximum(r, 0.01)
    slope = -(np.interp(t + 0.02, ts, rs) - np.interp(t - 0.02, ts, rs)) / (0.04 * length)
    z = np.sqrt(np.clip(1.0 - u * u, 0, 1))
    n = np.sqrt(1.0 + slope * slope)
    w.lay(img, (abs(u) <= 1.0) & (t >= ts[0]) & (t <= ts[-1]), ((-u * ay + slope * ax) / n, (u * ax + slope * ay) / n, z / n), tones, t=t, **k)


def _polygon(w, pts):
    """Masque d'un polygone dans la fenêtre, bords nets."""
    big = Image.new("L", ((w.x1 - w.x0) * 4, (w.y1 - w.y0) * 4))
    ImageDraw.Draw(big).polygon([((x - w.x0) * 4, (y - w.y0) * 4) for x, y in pts], fill=255)
    return np.asarray(big.resize((w.x1 - w.x0, w.y1 - w.y0), Image.BOX)) >= 128


def _depth(mask):
    """Distance de chaque pixel du masque au bord de la forme."""
    edge = np.argwhere(_grow(mask) & ~mask)
    out = np.full(mask.shape, 99.0)
    if len(edge):
        out[mask] = np.sqrt(((np.argwhere(mask)[:, None, :] - edge[None]) ** 2).sum(2)).min(1) - 0.5
    return out


def plate(img, pts, tones, bevel=2.5, dome=0.35, face=(0.0, 0.0), smooth=False, **k):
    """Forme libre : arête arrondie sur « bevel » pixels, courbure d'ensemble « dome », inclinaison « face » du plan."""
    pts = spline(pts, True) if smooth else pts
    xs, ys = np.array(pts, float).T
    w = Window(xs, ys, 7)
    mask = _polygon(w, pts)
    if not mask.any():
        return
    t = 1.0 - np.clip(_depth(mask) / bevel, 0, 1)
    h = np.pad(bevel * np.sqrt(1.0 - t * t), 1, mode="edge")
    h = sum(np.roll(h, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)) / 9.0
    gy, gx = np.gradient(h)
    nx = -gx[1:-1, 1:-1] + face[0] + dome * (w.x - xs.mean()) / max(1.0, np.ptp(xs) / 2)
    ny = -gy[1:-1, 1:-1] + face[1] + dome * (w.y - ys.mean()) / max(1.0, np.ptp(ys) / 2)
    n = np.sqrt(nx * nx + ny * ny + 1.0)
    w.lay(img, mask, (nx / n, ny / n, 1.0 / n), tones, **k)


def at(ox, oy, deg=0.0, k=1.0):
    """Repère local tourné de « deg » (sens horaire) autour de (ox, oy)."""
    c, s = math.cos(math.radians(deg)) * k, math.sin(math.radians(deg)) * k
    return lambda x, y: (ox + x * c - y * s, oy + x * s + y * c)


def dots(img, col, *points):
    """Pixels isolés."""
    for x, y in points:
        put_px(img, int(math.floor(x)), int(math.floor(y)), col)


def line(img, col, *points):
    """Ligne brisée d'un pixel."""
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        draw_line_px(img, int(math.floor(x0)), int(math.floor(y0)), int(math.floor(x1)), int(math.floor(y1)), col)


def dim(tones, k=0.45):
    """Même matière à l'ombre : tons tirés vers l'indigo."""
    return [lerp_color(c, NIGHT[0], k) for c in tones]


def stack(img, layer):
    """Pose un calque entier : ombre portée puis trait d'encre sur ce qu'il recouvre."""
    px, top = np.array(img), np.asarray(layer)
    solid, mask = px[..., 3] > 120, top[..., 3] > 120
    shade = _slide(mask, 2, 3) & ~mask & solid
    px[shade, :3] = px[shade, :3] * 0.6 + np.array(NIGHT[1][:3]) * 0.4
    px[_grow(mask) & ~mask & solid] = INK
    img.paste(Image.fromarray(px))
    img.alpha_composite(layer)


def turn(yaw=0.0, pitch=0.0, roll=0.0):
    """Rotation dans l'espace (x à droite, y en bas, z vers le joueur) : lacet vers la droite, tangage vers le haut, roulis horaire."""
    (cy, sy), (cp, sp), (cr, sr) = ((math.cos(math.radians(a)), math.sin(math.radians(a))) for a in (yaw, pitch, roll))
    y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    p = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    r = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
    return y @ p @ r


def finish(img, glows=()):
    """Contour d'encre puis halos (x, y, rayon, couleur, force)."""
    out = add_outline(img, INK)
    for x, y, r, col, a in glows:
        glow_on_empty(out, x, y, r, r, col, a)
    return out


def bolt(img, p0, p1, tones, seed):
    """Arc électrique en zigzag : gaine colorée, cœur blanc."""
    (x0, y0), (x1, y1) = p0, p1
    n = max(3, int(math.hypot(x1 - x0, y1 - y0) / 4))
    pts = [(x0 + (x1 - x0) * i / n + (hash2d(i, 1, seed) % 9 - 4) * 0.75 * (0 < i < n),
            y0 + (y1 - y0) * i / n + (hash2d(i, 2, seed) % 9 - 4) * 0.75 * (0 < i < n)) for i in range(n + 1)]
    for ox, oy in ((1, 0), (0, 1), (-1, 0)):
        line(img, tones[2], *[(x + ox, y + oy) for x, y in pts])
    line(img, WHITE, *pts)


def burst(img, x, y, r, tones, seed):
    """Étoile de choc : pointes inégales, cœur blanc."""
    for k, tone in ((1.0, tones[1]), (0.72, tones[2]), (0.45, WHITE)):
        pts = []
        for i in range(18):
            reach = r * k * (0.55 + 0.45 * (hash2d(i, 3, seed) % 5) / 4 if i % 2 == 0 else 0.36)
            pts.append((x + math.cos(math.tau * i / 18) * reach, y + math.sin(math.tau * i / 18) * reach))
        plate(img, pts, [tone], line=INK if k == 1.0 else None)


def shards(img, x, y, n, near, far, tones, seed):
    """Éclats anguleux projetés autour d'un choc."""
    for i in range(n):
        h = hash2d(i, 11, seed)
        a, d, r = math.radians(h % 360), near + (h >> 9) % 97 / 96 * (far - near), 1.6 + (h >> 17) % 5 * 0.5
        F = at(x + math.cos(a) * d, y + math.sin(a) * d, h >> 5 & 255)
        plate(img, [F(-r, -r * 0.6), F(r * 1.2, -r * 0.2), F(-r * 0.3, r)], tones, bevel=1)


def fringes(img):
    """Aberration chromatique de la Rémanence : franges cyan à gauche, magenta à droite, autour du dessin seulement."""
    solid = np.asarray(img)[..., 3] > 120
    px = np.zeros((NW, NW, 4), np.uint8)
    px[_slide(solid, 1, 0)] = (*MAGENTA[2][:3], 170)
    px[_slide(solid, -1, 0)] = (*CYAN[2][:3], 170)
    out = Image.fromarray(px)
    out.alpha_composite(img)
    return out


def glitch(img, seed):
    """Déchirure d'image : bandes horizontales décalées."""
    px = np.asarray(img)
    out = np.zeros_like(px)
    y = 0
    while y < NW:
        h = hash2d(y, 5, seed)
        size = 3 + h % 13
        dx = (h >> 8) % 15 - 7 if (h >> 4) % 5 < 2 else 0
        out[y:y + size] = np.roll(px[y:y + size], dx, axis=1)
        y += size
    out[:, :1] = out[:, -1:] = 0
    return Image.fromarray(out)


def dissolve(img, top, bottom):
    """Le bas du dessin s'effiloche en traits horizontaux, comme une image qui se perd."""
    px = np.array(img)
    for y in range(top, NW):
        gone = ((y - top) / (bottom - top)) ** 1.6
        for x in range(NW):
            if hash2d((x + y // 2 * 5) // 4, y // 2, 21) % 100 / 100 < gone:
                px[y, x, 3] = 0
    return Image.fromarray(px)


def gold_dust(img, seed):
    """Poussière d'or de la Rémanence, posée sur le vide."""
    for i in range(9):
        h = hash2d(i, 17, seed)
        x, y = 5 + h % 118, 6 + (h >> 8) % 108
        if img.getpixel((x, y))[3] == 0:
            dots(img, GOLD[2 + i % 3], (x, y))


def halo(x, y, r):
    """Intensité d'une lumière ronde, de 1 au centre à 0 au bord."""
    return 1.0 - np.hypot(XX - x, YY - y) / r


def cone(x, y, deg, half, reach):
    """Intensité d'un faisceau d'ouverture « half » degrés, nulle sur ses bords."""
    off = abs((np.degrees(np.arctan2(YY - y, XX - x)) - deg + 180) % 360 - 180)
    return np.clip(1.0 - np.hypot(XX - x, YY - y) / reach, 0, 1) * np.clip(1.0 - off / half, 0, 1)


def shine(img, power, col, steps=6, empty=False):
    """Lumière posée en paliers nets sur le dessin (ou, avec « empty », sur le vide seulement) ; « power » va de 0 à 1."""
    px = np.empty((NW, NW, 4), np.uint8)
    px[...] = col
    px[..., 3] = np.floor(np.clip(power, 0, 1) * steps) / steps * 255
    if empty:
        px[np.asarray(img)[..., 3] > 0, 3] = 0
    img.alpha_composite(Image.fromarray(px))


# ---------------------------------------------------------------- Visages sculptés

class Face:
    """Masque en relief vu de trois quarts : « u » et « v » vont de -1 à 1 sur le visage (droite, menton), P revient à l'image."""

    def __init__(self, cx, cy, rx, ry, yaw=25.0, roll=0.0, jaw=0.28, relief=1.0, nose=1.0, smile=0.0, open_=0.0):
        self.cx, self.cy, self.rx, self.ry, self.jaw = cx, cy, rx, ry, jaw
        self.cos, self.sin = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        self.c, self.s = math.cos(math.radians(roll)), math.sin(math.radians(roll))
        r = max(rx, ry)
        self.w = w = Window((cx - r, cx + r), (cy - r, cy + r), 8)
        a = ((w.x - cx) * self.c + (w.y - cy) * self.s) / rx
        self.v = v = ((w.y - cy) * self.c - (w.x - cx) * self.s) / ry
        a = a / self._half(v)
        self.mask = a * a + v * v <= 1.0
        z = np.sqrt(np.clip(1.0 - a * a - v * v, 0, 1))
        self.u = u = a * self.cos - z * self.sin

        def bump(x, y, sx, sy):
            return np.exp(-((u - x) / sx) ** 2 - ((v - y) / sy) ** 2)

        h = 0.10 * (bump(-0.36, -0.30, 0.30, 0.10) + bump(0.36, -0.30, 0.30, 0.10))  # arcades
        h -= 0.16 * (bump(-0.37, -0.10, 0.22, 0.13) + bump(0.37, -0.10, 0.22, 0.13))  # orbites
        h += 0.10 * (bump(-0.37, -0.07, 0.16, 0.09) + bump(0.37, -0.07, 0.16, 0.09))  # paupières
        h += 0.09 * (bump(-0.52, 0.18, 0.24, 0.16) + bump(0.52, 0.18, 0.24, 0.16)) * (1 + max(smile, 0))  # pommettes
        h += nose * (0.20 * bump(0, 0.02, 0.10, 0.22) + 0.22 * bump(0, 0.20, 0.12, 0.09) + 0.08 * bump(0, 0.23, 0.22, 0.06))  # nez
        curve = v - 0.52 + smile * 0.55 * u * u
        lips = np.exp(-(u / 0.34) ** 4)
        h += lips * 0.09 * np.exp(-((curve + 0.07) / 0.05) ** 2)
        h += lips * 0.11 * np.exp(-((curve - 0.09 - open_ * 0.2) / 0.06) ** 2)
        h -= lips * 0.07 * np.exp(-(curve / 0.035) ** 2)
        h += 0.10 * bump(0, 0.86, 0.26, 0.12)  # menton
        gy, gx = np.gradient(h * relief * (rx + ry) / 2)
        na, nv, nz = a / rx * r, v / ry * r, z + 0.25
        x, y = na * self.c - nv * self.s, na * self.s + nv * self.c
        k = np.sqrt(x * x + y * y + nz * nz)
        x, y, nz = x / k - gx, y / k - gy, nz / k
        k = np.sqrt(x * x + y * y + nz * nz)
        self.normal = x / k, y / k, nz / k

    def _half(self, v):
        """Demi-largeur relative du visage : le bas s'affine vers le menton."""
        return 1.0 - self.jaw * np.clip(np.asarray(v, float), 0, 1) ** 1.7 - 0.06 * np.clip(-np.asarray(v, float), 0, 1) ** 3

    def P(self, u, v):
        """Point de l'image correspondant à (u, v) sur le visage."""
        z = math.sqrt(max(0.0, 1.0 - min(1.0, u * u + v * v)))
        a = (u * self.cos + z * self.sin) * float(self._half(v)) * self.rx
        b = v * self.ry
        return self.cx + a * self.c - b * self.s, self.cy + a * self.s + b * self.c

    def skin(self, img, tones, where=True, **k):
        """Pose la matière du visage, ou d'une partie du visage."""
        self.w.lay(img, self.mask & where, self.normal, tones, **k)

    def fill(self, img, where, tone, line=None):
        """Aplat sur une zone du visage donnée en coordonnées (u, v)."""
        self.w.lay(img, self.mask & where, self.normal, [tone], line=line)

    def trace(self, img, col, *points):
        """Trait souple passant par des points (u, v)."""
        line(img, col, *[self.P(*q) for q in spline(points, step=6)])


# ---------------------------------------------------------------- Le Collecteur

ENAMEL = [STEEL[0], STEEL[1], STEEL[2], STEEL[3], STEEL[4], STEEL[5], WHITE]
MACHINE = [INK, NIGHT[0], NIGHT[1], NIGHT[2], NIGHT[3], STEEL[2]]
CRANE = [RUST[0], RUST[1], GOLD[1], GOLD[2], GOLD[3], GOLD[4]]
TAR = [INK, INK, NIGHT[0], NIGHT[1], NIGHT[2], NIGHT[3]]
HOT = [RED[0], RED[1], RED[2], RED[3], WHITE]
AMBER = [RED[1], ORANGE[1], ORANGE[2], ORANGE[3], WHITE]
SHADE = (2, 3, 0.45)

# couronne (x, y, angle), mâchoire, tête du mât, pointe de flèche, griffe (x, y, lacet, tangage, roulis, ouverture, taille),
# (genou, pied) avant, arrière et lointain, œil, faisceaux du gyrophare
COLLECTEUR = [
    ((48, 84, 0), 0, (19, 10), (105, 6), (105, 35, 16, -76, 22, 0.10, 0.9),
     (((97, 84), (114, 122)), ((16, 82), (13, 122)), ((66, 100), (64, 117))), 1.0, ((184, 34), (4, 34))),
    ((48, 86, 1), 2, (20, 11), (104, 8), (100, 38, 24, -73, 30, 0.17, 0.9),
     (((97, 86), (114, 122)), ((15, 84), (13, 122)), ((66, 101), (64, 117))), 0.7, ((215, 20), (35, 20))),
    ((48, 87, -8), 32, (20, 14), (68, 6), (84, 34, 68, -12, 42, 0.68, 0.95),
     (((97, 90), (114, 122)), ((15, 84), (13, 122)), ((64, 102), (62, 117))), 1.6, ((200, 46), (-12, 40))),
    ((51, 86, -14), 15, (21, 15), (94, 9), (102, 42, -46, -58, 0, 0.56, 0.88),
     (((94, 92), (114, 122)), ((14, 82), (15, 122)), ((66, 102), (64, 117))), 0.0, ()),
]

CLAW_SHUT = np.array([(4, 1), (14, 4), (19, 16), (14, 29), (3, 38)], float)
CLAW_OPEN = np.array([(4, 1), (22, 0), (36, 10), (39, 24), (30, 38)], float)


def _truss(s, p0, p1, w0, w1, n, tones=CRANE, **k):
    """Poutre en treillis : fond d'ombre, croisillons, deux membrures."""
    (x0, y0), (x1, y1) = p0, p1
    length = math.hypot(x1 - x0, y1 - y0)
    nx, ny = -(y1 - y0) / length, (x1 - x0) / length

    def edge(t, side):
        half = side * (w0 + (w1 - w0) * t) / 2
        return x0 + (x1 - x0) * t + nx * half, y0 + (y1 - y0) * t + ny * half

    plate(s, [edge(0, -1), edge(1, -1), edge(1, 1), edge(0, 1)], [NIGHT[0], NIGHT[0], NIGHT[1]], **k)
    for i in range(n):
        side = 0.8 if i % 2 else -0.8
        line(s, tones[2], edge(i / n, side), edge((i + 1) / n, -side))
    for side in (1, -1):
        lit = side * nx + side * ny * 1.3 < 0
        line(s, tones[2 if lit else 1], edge(0, side * 0.6), edge(1, side * 0.6))
        line(s, tones[4 if lit else 3], edge(0, side), edge(1, side))


def _opaque(s):
    """Masque des pixels déjà peints."""
    return np.asarray(s.getchannel("A")) > 120


def _hazard(x, y, t):
    """Bandes d'avertissement en biais."""
    return ((x + y) // 4 % 2).astype(int)


def ribbon(path, widths):
    """Contour d'une lame de largeur variable le long d'une courbe."""
    p = np.array(spline(path), float)
    n = np.gradient(p, axis=0)[:, ::-1] * (-1, 1)
    n = n / np.maximum(np.linalg.norm(n, axis=1), 1e-6)[:, None]
    w = np.interp(np.linspace(0, 1, len(p)), np.linspace(0, 1, len(widths)), widths)[:, None]
    return [tuple(q) for q in np.vstack([p + n * w, (p - n * w)[::-1]])]


def _grapple(s, hub, M, spread, size):
    """Grappin à quatre griffes vu dans l'espace : vérins, coques peintes, pointes d'acier, œil de lecture dans la paume."""
    def cast(p):
        q = M @ np.array(p, float) * size
        near = 1.0 + q[2] / 130.0
        return hub[0] + q[0] * near, hub[1] + q[1] * near, q[2], near

    profile = CLAW_SHUT + (CLAW_OPEN - CLAW_SHUT) * spread
    blades = []
    for i in range(4):
        a = math.radians(i * 90)
        path = [cast((r * math.cos(a), r * math.sin(a), z)) for r, z in profile]
        blades.append((path[2][2], a, path))
    blades.sort(key=lambda b: b[0])

    def draw(depth, a, path):
        far = depth < 0
        steel, paint, dark = (dim(t, 0.5 if far else 0.0) for t in (ENAMEL, CRANE, MACHINE))
        k = size * path[2][3]
        flat = [q[:2] for q in path]
        plate(s, ribbon(flat, [2.5 * k, 4.6 * k, 5.4 * k, 4.2 * k, 0.4]), steel, bevel=3, dome=0.6, drop=SHADE)
        plate(s, ribbon(spline(flat)[:17], [3.2 * k, 4.8 * k, 5.4 * k]), [paint, TAR], bevel=2.5, dome=0.6,
              mat=lambda x, y, t: _hazard(x, y, t) * (np.hypot(x - flat[2][0], y - flat[2][1]) < 6 * k))
        rod = cast((4 * math.cos(a), 4 * math.sin(a), -13))
        tube(s, [rod[:2], flat[1]], 1.3 * k, dark, smooth=False)
        ball(s, *flat[1], 2.2 * k, 2.2 * k, steel)

    for blade in (b for b in blades if b[0] < 0):
        draw(*blade)
    top, mid = cast((0, 0, -17)), cast((0, 0, 1))
    lathe(s, top[:2], mid[:2], [(0, 3 * size), (0.35, 4 * size), (0.45, 7.5 * size), (1, 8 * size)], ENAMEL, drop=SHADE)
    if M[2, 2] > 0.15:
        flat = 0.4 + 0.6 * M[2, 2]
        ball(s, *mid[:2], 9 * size, 9 * size * flat, MACHINE)
        ball(s, *mid[:2], 6 * size, 6 * size * flat, HOT, line=RED[0])
    for blade in (b for b in blades if b[0] >= 0):
        draw(*blade)


def _rust(s, *streaks):
    """Coulures de rouille sous les boulons, seulement sur l'émail clair."""
    for x, y, n in streaks:
        for i, j in [(0, j) for j in range(n)] + [(1, j) for j in range(n // 3)] + [(-1, 0)] * (n > 5):
            q = (int(x) + i, int(y) + j)
            c = s.getpixel(q)
            if c[2] > 140 and c[2] >= c[0]:
                s.putpixel(q, lerp_color(c, RUST[2] if j else RUST[1], 0.85 if j < n * 0.6 else 0.45))


def _half_sun(s, x, y, r):
    """Logo HELIA : demi-soleil à rayons sur sa ligne d'horizon."""
    for a in range(-160, -19, 35):
        c, d = math.cos(math.radians(a)), math.sin(math.radians(a))
        line(s, GOLD[2], (x + c * (r + 2), y + d * (r + 2)), (x + c * (r + 4), y + d * (r + 4)))
    for j in range(int(r) + 1):
        half = math.sqrt(max(0, r * r - j * j))
        line(s, GOLD[3 if j > r * 0.4 else 2], (x - half, y - j), (x + half, y - j))
    line(s, GOLD[1], (x - r - 3, y + 2), (x + r + 3, y + 2))


def _crane_leg(s, hip, knee, foot, far=False):
    """Patte de grue : deux treillis, vérin, genou d'émail, tibia blindé, patin de stabilisation."""
    paint, shell, dark, tar = (dim(t, 0.55 if far else 0.0) for t in (CRANE, ENAMEL, MACHINE, TAR))
    fx, fy = foot
    ankle = (fx, fy - 8)
    _truss(s, hip, knee, 11, 9, 4, paint, drop=SHADE)
    rod = ((knee[0] * 0.45 + ankle[0] * 0.55), (knee[1] * 0.45 + ankle[1] * 0.55))
    tube(s, [(hip[0] * 0.8 + knee[0] * 0.2, hip[1] + 6), rod], 2.2, dark, smooth=False, drop=SHADE)
    tube(s, [((hip[0] + rod[0]) / 2, (hip[1] + 6 + rod[1]) / 2), rod], 1.1, shell, smooth=False)
    _truss(s, knee, ankle, 9, 7, 5, paint, drop=SHADE)
    L = at(*knee, math.degrees(math.atan2(ankle[1] - knee[1], ankle[0] - knee[0])) - 90, math.dist(knee, ankle) / 32)
    plate(s, [L(-6, 4), L(6, 4), L(7, 14), L(3, 23), L(0, 27), L(-4, 22), L(-7, 13)], shell, bevel=3, drop=SHADE)
    ball(s, *knee, 8, 8, shell, drop=SHADE)
    ball(s, *knee, 4, 4, paint)
    dots(s, INK, knee, (knee[0] - 1, knee[1]))
    plate(s, [(fx - 5, fy - 11), (fx + 5, fy - 11), (fx + 6, fy - 5), (fx - 6, fy - 5)], dark, bevel=2, drop=SHADE)
    plate(s, [(fx - 7, fy - 6), (fx + 7, fy - 6), (fx + 11, fy + 1), (fx + 11, fy + 3), (fx - 11, fy + 3), (fx - 11, fy + 1)], [paint, tar],
          bevel=2, mat=_hazard, drop=SHADE)
    if not far:
        _rust(s, (*L(-3, 10), 9), (*L(3, 12), 5), (knee[0] - 5, knee[1] + 2, 4))


def _teeth(s, points, dx, dy, half):
    """Rangée de dents de godet : prismes d'acier effilés vers (dx, dy)."""
    for x, y in points:
        plate(s, [(x - half, y), (x + half, y), (x + half * 0.5 + dx, y + dy), (x - half * 0.3 + dx, y + dy)], ENAMEL, bevel=1.6)


def _cargo(s, P):
    """Biens saisis, sanglés à l'arrière : cube VITE et télévision."""
    plate(s, [P(-40, -20), P(-20, -20), P(-20, -15), P(-40, -15)], MACHINE, bevel=2)
    plate(s, [P(-39, -36), P(-21, -36), P(-21, -20), P(-39, -20)], ORANGE[:1] + ORANGE, bevel=2.5, drop=SHADE)
    for u in (0, 1):
        line(s, WHITE, P(-37 + u, -33), P(-34 + u, -25), P(-30 + u, -33))
    plate(s, [P(-38, -48), P(-22, -48), P(-22, -36), P(-38, -36)], [VIOLET[0], VIOLET[0], VIOLET[1], VIOLET[2]], bevel=2)
    plate(s, [P(-36, -46), P(-28, -46), P(-28, -38), P(-36, -38)], [CYAN[0], CYAN[1], CYAN[2], CYAN[3]], bevel=1.5)


FONT = {c: g.split("/") for c, g in {
    "S": "###/#../###/..#/###", "A": "###/#.#/###/#.#/#.#", "I": "#/#/#/#/#", "E": "###/#../##./#../###",
}.items()}


def text(img, P, x, y, word, col):
    """Texte en lettres de 3×5 pixels : la ligne suit la pente du repère, les lettres restent droites."""
    ox, oy = P(x, y)
    slope, pen = P(x + 1, y)[1] - oy, 0
    for ch in word:
        for j, row in enumerate(FONT[ch]):
            dots(img, col, *[(ox + pen + i, oy + pen * slope + j) for i, bit in enumerate(row) if bit == "#"])
        pen += len(FONT[ch][0]) + 1


def _crane_eye(s, P, x, y, power):
    """Œil de lecture : bague d'acier, verre rouge, iris braqué vers la droite ; éteint et fendu si « power » vaut 0."""
    cx, cy = P(x, y)
    ball(s, cx, cy, 10, 10, STEEL[:5], drop=SHADE)
    ball(s, cx, cy, 8.4, 8.4, [INK, NIGHT[0], NIGHT[1]])
    if not power:
        ball(s, cx, cy, 7, 7, [NIGHT[0], RED[0], RED[0], RED[1]], line=None)
        line(s, INK, (cx - 5, cy - 5), (cx, cy - 1), (cx - 2, cy + 2), (cx + 4, cy + 6))
        line(s, RED[3], (cx - 4, cy - 5), (cx + 1, cy - 1), (cx - 1, cy + 2), (cx + 5, cy + 6))
        return
    ball(s, cx, cy, 7, 7, HOT[:4], line=None)
    ball(s, cx + 1.5, cy + 0.5, 4, 4, [RED[2], RED[3], WHITE] if power > 1 else [RED[1], RED[2], RED[3]], line=RED[0], lift=0.2)
    ball(s, cx + 2, cy + 0.5, 1.7 * min(power, 1.4), 1.7 * min(power, 1.4), [WHITE], line=None)
    line(s, WHITE, (cx - 4, cy - 4), (cx - 3, cy - 5), (cx - 2, cy - 5))


def _cabin(s, P):
    """Cabine d'émail blanc : tôles rivetées, ouïes, logo, liseré d'or, rouille."""
    shell = [(-26, -36), (-22, -49), (-10, -56), (12, -57), (28, -51), (38, -40), (43, -28), (38, -20), (14, -16), (-18, -14), (-26, -22)]
    plate(s, [P(*q) for q in shell], ENAMEL, bevel=6, dome=0.5, drop=SHADE)
    line(s, STEEL[1], P(2, -45), P(-1, -30), P(1, -17))
    line(s, WHITE, P(3, -45), P(0, -30), P(2, -17))
    line(s, GOLD[1], P(-24, -20), P(-17, -17), P(14, -18), P(36, -22))
    line(s, GOLD[3], P(-24, -21), P(-17, -18), P(14, -19), P(36, -23))
    for i in range(3):
        line(s, STEEL[0], P(-20 + i * 4, -28), P(-19 + i * 4, -23))
        line(s, WHITE, P(-19 + i * 4, -28), P(-18 + i * 4, -23))
    _half_sun(s, *P(-11, -35), 6)
    rivets = [P(x, y) for x, y in ((-22, -39), (-17, -48), (-3, -51), (-4, -23), (6, -20), (17, -21), (30, -23))]
    dots(s, STEEL[1], *rivets)
    _rust(s, *[(x, y + 1, 4 + hash2d(i, 5) % 6) for i, (x, y) in enumerate(rivets)], (*P(-6, -53), 6), (*P(12, -22), 3), (*P(-24, -33), 7))


def _jib(s, P, mast, tip, hook, slack):
    """Potence : mât, flèche, contrepoids, câble jusqu'au crochet du grappin."""
    _truss(s, P(-22, -20), mast, 11, 9, 6)
    x, y = mast[0] - 11, mast[1] + 1
    _truss(s, (x, y), tip, 10, 6, 12)
    plate(s, [(x - 4, y - 6), (x + 7, y - 6), (x + 7, y + 11), (x - 4, y + 11)], MACHINE, bevel=2.5)
    ball(s, *mast, 6, 6, ENAMEL, drop=SHADE)
    ball(s, *mast, 2.5, 2.5, CRANE)
    tube(s, [tip, ((tip[0] + hook[0]) / 2 + 4 * slack, (tip[1] + hook[1]) / 2 - 6 * slack), hook], 1.0, ENAMEL[1:5])
    ball(s, *tip, 4.5, 4.5, MACHINE)


def _bucket(s, H, dy):
    """Mâchoire inférieure : godet de pelleteuse."""
    rim = [(-7, -4), (8, 3), (50, 2), (57, -1), (59, 6), (50, 17), (32, 22), (6, 20), (-7, 10)]
    plate(s, [H(x, y + dy) for x, y in rim], CRANE, bevel=4, dome=0.5, drop=SHADE)


def _throat(s, P, H, tilt, jaw):
    """Fond de gueule ; une fournaise s'y allume quand la mâchoire s'ouvre."""
    maw = blank()
    plate(maw, [P(-14, -22), P(38, -24), H(52, 2), H(20, 12), H(0, 6)], [INK])
    for r, tone in ((34, RED[0]), (25, RED[1]), (15, ORANGE[1]), (8, ORANGE[3])) if jaw > 20 else ():
        ball(maw, *P(2, -14), r, r * 0.7, [tone], tilt + jaw / 2, line=None, clip=_opaque(maw))
    s.alpha_composite(maw)


def _crane_head(s, P, H, tilt, jaw, power):
    """Tête : gueule, cabine, œil sous sa visière de tôle, godet marqué « SAISIE », deux rangées de dents."""
    _throat(s, P, H, tilt, jaw)
    _bucket(s, H, -2)
    _teeth(s, [P(x, -24) for x in (8, 17, 26, 35)], 1, 15, 3)
    _cabin(s, P)
    plate(s, [P(6, -46), P(20, -47), P(33, -40), P(39, -29), P(30, -25), P(12, -25), P(6, -31)], MACHINE, bevel=2.5)
    _crane_eye(s, P, 24, -35, power)
    plate(s, [P(-2, -58), P(18, -59), P(33, -50), P(43, -34), P(40, -29), P(28, -41), P(16, -45), P(-1, -45)], ENAMEL, bevel=3, drop=SHADE)
    line(s, GOLD[2], P(1, -46), P(16, -46), P(28, -42), P(39, -32))
    _rust(s, (*P(6, -51), 5), (*P(21, -50), 6), (*P(31, -45), 4))
    _bucket(s, H, 0)
    text(s, H, 14, 8, "SAISIE", RUST[0])
    _teeth(s, [H(x, 5 - x * 0.05) for x in (20, 31, 42, 53)], 1, -10, 3.6)


def _short_circuit(s, P):
    """Touché : l'œil explose, arcs électriques, éclats d'émail et de gyrophare."""
    for i, (p0, p1) in enumerate((((24, -35), (44, -62)), ((24, -35), (2, -24)), ((-13, -62), (4, -74)), ((30, -10), (48, 8)))):
        bolt(s, P(*p0), P(*p1), CYAN, i)
    burst(s, *P(24, -36), 9, ORANGE, 4)
    shards(s, *P(22, -44), 9, 14, 34, ENAMEL[2:], 27)
    shards(s, *P(-13, -62), 5, 6, 16, AMBER, 3)


def _collecteur(f):
    """Unité de saisie HELIA : grue à trois pattes, gueule en godet, grappin."""
    (bx, by, tilt), jaw, mast, tip, (cx, cy, yaw, pitch, roll, spread, size), (front, rear, far), power, sweep = COLLECTEUR[f]
    s = blank()
    P = at(bx, by, tilt)
    M = turn(yaw, pitch) @ turn(roll=roll)
    lamp = P(-13, -62)
    _jib(s, P, mast, tip, (cx - M[0, 2] * 17 * size, cy - M[1, 2] * 17 * size), f == 2)
    _crane_leg(s, P(8, 6), *far, far=True)
    _cargo(s, P)
    plate(s, [P(-20, 2), P(20, 2), P(14, 13), P(-14, 13)], ENAMEL, bevel=3, drop=SHADE)
    ball(s, *P(0, 0), 25, 7, MACHINE, tilt, drop=SHADE)
    _crane_head(s, P, at(*P(-12, -22), tilt + jaw), tilt, jaw, power)
    _crane_leg(s, P(-17, 6), *rear)
    _crane_leg(s, P(17, 6), *front)
    lathe(s, P(-13, -55), P(-13, -59), [(0, 7), (1, 6)], MACHINE)
    ball(s, *lamp, 5, 5, AMBER)
    _grapple(s, (cx, cy), M, spread, size)
    tint_near(s, *lamp, 17, ORANGE[2], 0.4)
    if not power:
        _short_circuit(s, P)
    out = finish(s, [(*P(24, -35), 18, RED[2], 90)])
    for deg, half in sweep:
        shine(out, 0.85 * cone(*lamp, deg, half, 62 if math.cos(math.radians(deg)) > 0 else 36), ORANGE[1], 8, empty=True)
    return out


# ---------------------------------------------------------------- Le Contrôleur

UNIFORM = [INK, VIOLET[0], NIGHT[2], NIGHT[3], lerp_color(NIGHT[3], NIGHT[4], 0.5), NIGHT[4], lerp_color(NIGHT[4], STEEL[3], 0.5), STEEL[4]]
LINING = [MAGENTA[0], MAGENTA[0], MAGENTA[1], MAGENTA[2]]
CHROME = [NIGHT[0], STEEL[1], STEEL[0], STEEL[2], STEEL[4], STEEL[5], WHITE]
PATENT = [INK, INK, NIGHT[0], NIGHT[1], NIGHT[3], STEEL[4]]
BRASS = [GOLD[0], GOLD[1], GOLD[2], GOLD[3], GOLD[4]]
TICKET = [STEEL[2], STEEL[3], STEEL[4], STEEL[5], WHITE]
GLOVE = [STEEL[2], STEEL[3], STEEL[4], STEEL[5], WHITE]

# taille (x, y, angle), tête (dx, dy, angle), casquette soulevée (dx, dy, angle), pince (x, y, angle, ouverture), coude proche,
# montre (main, cadran), rotation des tourniquets, profondeur du train dans le tunnel, ruban de tickets
CONTROLEUR = [
    ((62, 83, 0), (18, -52, 4), (0, -4, 0), (75, 95, -6, 12), (27, 83), ((113, 39), (115, 57)), 0, 0.0,
     [(76, 85), (58, 80), (42, 65), (26, 58), (13, 68), (8, 87)]),
    ((62, 84, 1), (18, -51, 7), (0, -4, 0), (75, 97, -3, 5), (27, 85), ((113, 40), (111, 58)), 10, 0.25,
     [(76, 86), (58, 82), (42, 68), (27, 58), (15, 63), (8, 80)]),
    ((63, 82, 8), (18, -48, 9), (1, -7, -4), (84, 78, 2, 27), (46, 81), ((111, 9), (117, 28)), 48, 1.0,
     [(72, 86), (52, 84), (36, 70), (20, 78), (10, 64), (14, 46)]),
    ((67, 79, -7), (12, -45, -15), (7, -6, 34), (76, 92, 24, 15), (24, 81), ((107, 31), (115, 47)), 74, 0.1,
     [(74, 90), (54, 88), (38, 72), (26, 78), (13, 68), (8, 84)]),
]


# tickets échappés (x, y, angle)
FLYING = [
    [(118, 112, 24), (8, 104, -30), (50, 14, 40)],
    [(117, 104, 50), (9, 111, -12), (48, 10, 66)],
    [(116, 118, 30), (62, 12, 20), (8, 26, -40), (92, 116, -50)],
    [(116, 84, 30), (50, 12, -30), (121, 108, 10), (106, 66, 70), (8, 14, -20), (9, 100, 60)],
]


def _tripod(s, x, y, bars, r, tones=CHROME):
    """Tourniquet : moyeu à voyant et trois bras de chrome."""
    for deg, reach in bars:
        F = at(x, y, deg)
        lathe(s, F(3, 0), F(reach, 0), [(0, 2.7), (0.93, 2.7), (1, 1.8)], tones, drop=SHADE)
    ball(s, x, y, r, r, tones, drop=SHADE)
    ball(s, x, y, r * 0.62, r * 0.62, MACHINE)
    ball(s, x, y, r * 0.38, r * 0.38, RED, line=None)


def _cabinet(s, F, shade=0.0):
    """Borne de tourniquet : caisson d'acier, écran « X », fente à tickets, chiffre 0, bande d'avertissement."""
    shell, brass, screen = (dim(t, shade) for t in (ENAMEL, BRASS, [RED[0], INK, RED[0]]))
    plate(s, [F(-9, -17), F(-7, -20), F(7, -20), F(9, -17), F(9, 20), F(-9, 20)], shell, bevel=2.5, drop=SHADE)
    line(s, dim(RED, shade)[2], F(-5, -17), F(5, -17))
    plate(s, [F(-6, -14), F(6, -14), F(6, -3), F(-6, -3)], screen, bevel=1.5)
    for u, tone in ((0, RED[2]), (1, RED[3])):
        line(s, dim([tone], shade)[0], F(-3 + u, -11), F(3 + u, -5))
        line(s, dim([tone], shade)[0], F(3 + u, -11), F(-3 + u, -5))
    plate(s, [F(-5, 1), F(5, 1), F(5, 4), F(-5, 4)], brass, bevel=1)
    line(s, INK, F(-3, 2.5), F(4, 2.5))
    ball(s, *F(0, 10), 2.6, 3.2, dim(VIOLET, shade)[1:3], line=None)
    ball(s, *F(0, 10), 1, 1.8, [WHITE], line=None)


def _ticket(s, F, tones, stripe):
    """Ticket : carton clair, bande magnétique, trou de poinçon."""
    plate(s, [F(-3.4, -5.5), F(3.4, -5.5), F(3.4, 5.5), F(-3.4, 5.5)], tones, bevel=1.2, line=VIOLET[0])
    line(s, stripe, F(-1.2, -4.5), F(-1.2, 4.5))
    dots(s, NIGHT[0], F(1.8, 3))


def _ticket_skirt(s, P, sway):
    """Jupe de tickets en écailles, de plus en plus violette et clairsemée vers le bas."""
    for row in range(5, -1, -1):
        n = 5 + row
        fade = row / 6
        tones = [lerp_color(c, VIOLET[2], fade * 0.7) for c in TICKET]
        for i in sorted(range(n), key=lambda i: -abs(i - n / 2)):
            u = i / (n - 1) * 2 - 1
            h = hash2d(i, row, 31)
            if row == 5 and h % 4 == 0:
                continue
            x = u * (16 + row * 5.4) + sway * fade * 4 + (row % 2) * 1.5
            y = 3 + row * 6 + abs(u) * 1.5 + (h % 3 if row > 3 else 0)
            if P(x, y)[0] < 7:
                continue
            _ticket(s, at(*P(x, y), -u * (14 + row * 2) + sway * fade * 10 + (h >> 4) % 9 - 4), tones, lerp_color(MAGENTA[2], VIOLET[1], fade * 0.5))


def _ticket_ribbon(s, path):
    """Rouleau de tickets qui se dévide : bande de papier ombrée selon son inclinaison, filet magenta, perforations."""
    p = np.array(spline(path, step=6), float)
    n = np.gradient(p, axis=0)[:, ::-1] * (-1, 1)
    n = n / np.linalg.norm(n, axis=1)[:, None]
    half = 3.8
    band = blank()
    for i in range(len(p) - 1):
        quad = [p[i] + n[i] * half, p[i + 1] + n[i + 1] * half, p[i + 1] - n[i + 1] * half, p[i] - n[i] * half]
        plate(band, quad, [(STEEL[3], STEEL[4], STEEL[5], WHITE)[int(3.9 * abs(n[i][0] * 0.35 + n[i][1] * 0.94))]], line=None)
    for i in range(len(p) - 1):
        line(band, MAGENTA[2], p[i] + n[i] * half * 0.4, p[i + 1] + n[i + 1] * half * 0.4)
        if i % 4 == 2:
            line(band, VIOLET[1], p[i] + n[i] * (half - 0.5), p[i] - n[i] * (half - 0.5))
    stack(s, band)


def _void_face(s, H, train):
    """Visage absent : un tunnel de métro bordé de Rémanence ; « train » rapproche les phares."""
    for dx, tone in ((1.5, MAGENTA[2]), (-1.5, CYAN[2]), (0, WHITE)):
        ball(s, *H(dx, 5), 12.5, 15, [tone], line=None)
    ball(s, *H(0, 5), 11.2, 13.8, [INK], line=None)
    for k, tone in ((0.86, NIGHT[1]), (0.8, INK), (0.62, VIOLET[0]), (0.56, INK), (0.38, VIOLET[1]), (0.33, INK)):
        ball(s, *H(3.2 * (1 - k), 5 + 2.5 * (1 - k)), 11.2 * k, 13.8 * k, [tone], line=None)
    for side in (-1, 1):
        line(s, NIGHT[3], H(side * 5 + 1, 16), H(3 + side, 8))
    if train < 0.5:
        reach = train * 6
        dots(s, WHITE, H(2 - reach, 7), H(3 - reach, 7), H(4 + reach, 7), H(5 + reach, 7))


def _headlights(s, H):
    """Le train arrive : deux phares et leur reflet étiré."""
    for side in (-1, 1):
        x, y = H(side * 5.6, 8)
        for r, tone in ((5.6, ORANGE[2]), (4.9, GOLD[3]), (3.8, WHITE)):
            ball(s, x, y, r, r * 1.05, [tone], line=None)
        shine(s, np.where(abs(YY - y) < 1, 1.0 - abs(XX - x) / 26, 0), GOLD[4], 8)


def _cap(s, H):
    """Casquette de contrôleur : calot tendu, bandeau à plaque « 0 », visière vernie."""
    crown = [H(-15, -4), H(-20, -12), H(-15, -19), H(0, -22), H(15, -19), H(21, -12), H(17, -5), H(0, -3)]
    plate(s, crown, UNIFORM, bevel=4, dome=0.6, smooth=True, drop=SHADE)
    ball(s, *H(0, -16), 15, 4.4, UNIFORM[2:], line=NIGHT[0], lift=0.25)
    plate(s, [H(-14, -8), H(0, -6), H(16, -9), H(16, -2), H(0, 1), H(-13, -2)], [INK, NIGHT[0], NIGHT[1], VIOLET[0]], bevel=2)
    line(s, GOLD[2], H(-14, -8), H(0, -6), H(16, -9))
    line(s, GOLD[1], H(-13, -2), H(0, 1), H(16, -2))
    plate(s, [H(-6, 0), H(4, 1), H(16, -2), H(25, 3), H(24, 7), H(14, 5), H(2, 6), H(-5, 5)], PATENT, bevel=2.5, dome=0.6, smooth=True, drop=SHADE)
    line(s, STEEL[4], H(8, 1), H(16, 0), H(21, 3))
    ball(s, *H(7, -11), 4.6, 5.4, BRASS, drop=SHADE)
    ball(s, *H(7, -11), 1.6, 2.6, [INK], line=GOLD[1])


def _punch(s, x, y, deg, gape):
    """Pince à composter géante : branches à ressort, pivot de laiton, mâchoires en C, poinçon et matrice."""
    for side in (1, -1):
        F = at(x, y, deg - side * gape)
        tube(s, [F(-2, side * 3), F(-14, side * 9), F(-34, side * 6)], [4, 3.4, 3], CHROME, drop=SHADE)
        ball(s, *F(-35, side * 6), 3.4, 3.4, RED)
    for side in (1, -1):
        F = at(x, y, deg - side * gape)
        for i in range(4):
            G = at(*F(13 + i * 5, -side * 4), deg - side * gape + side * 90)
            plate(s, [G(-1, -2.5), G(-1, 2.5), G(6, 0.6)], ENAMEL[2:], bevel=1.2)
        jaw = [(-7, 1), (-3, -9), (10, -14), (36, -14), (43, -9), (43, -1), (33, -1), (32, -5), (12, -5), (6, 2)]
        plate(s, [F(u, side * v) for u, v in jaw], CHROME, bevel=4.5, dome=0.4, drop=SHADE)
        if side > 0:
            lathe(s, F(38, -3), F(38, 5), [(0, 3.4), (0.7, 3.4), (1, 2)], BRASS)
        else:
            lathe(s, F(38, 2), F(38, -1), [(0, 5), (1, 5)], BRASS)
        for t in (16, 24, 32):
            dots(s, STEEL[0], F(t, -side * 9.5), F(t + 1, -side * 9.5))
    ball(s, x, y, 7, 7, BRASS, drop=SHADE)
    ball(s, x, y, 3, 3, CHROME)


def _pocket_watch(s, hand, dial):
    """Montre arrêtée à 6 h 12, au bout de sa chaîne."""
    (hx, hy), (x, y) = hand, dial
    for i in range(9):
        t = i / 8
        dots(s, BRASS[4 if i % 2 else 2], (hx + (x - hx) * t + math.sin(t * math.pi) * 1.5, hy + (y - 8 - hy) * t))
    ball(s, x, y - 9, 2, 2, BRASS)
    ball(s, x, y, 8.5, 8.5, BRASS, drop=SHADE)
    ball(s, x, y, 6.6, 6.6, [CYAN[3], CYAN[4], WHITE], line=GOLD[0], lift=0.3)
    for i in range(12):
        dots(s, STEEL[1] if i % 3 == 0 else STEEL[3], (x + math.sin(math.tau * i / 12) * 5.6, y - math.cos(math.tau * i / 12) * 5.6))
    line(s, INK, (x, y), (x, y + 3))
    line(s, INK, (x, y), (x + 4, y - 1.4))


def _sleeve(s, shoulder, elbow, hand, w0, w1, tones=UNIFORM):
    """Manche d'uniforme à revers galonné ; rend le repère de la main."""
    tube(s, [shoulder, elbow, hand], [w0, (w0 + w1) / 2 + 0.5, w1], tones, drop=SHADE)
    a = math.degrees(math.atan2(hand[1] - elbow[1], hand[0] - elbow[0]))
    C = at(*hand, a)
    lathe(s, C(-5, 0), C(2, 0), [(0, w1 + 1), (1, w1 + 1.6)], tones, drop=SHADE)
    for u in (-3, -1):
        line(s, GOLD[2], C(u, -w1 - 1), C(u, w1 + 1))
    return C


def _fist(s, C, r):
    """Main gantée refermée : dos de la main et quatre doigts."""
    ball(s, *C(r, 0), r, r * 0.95, GLOVE, drop=SHADE)
    for i in range(4):
        ball(s, *C(r * 1.55, (i - 1.5) * r * 0.5), r * 0.52, r * 0.36, GLOVE, line=STEEL[1])


def _hump(s, P, lean, spin):
    """Bosse de bornes et de tourniquets qui pousse dans le dos."""
    for x, y, deg, k in ((-37, -36, -58, 0.66), (-29, -49, -26, 0.8)):
        F = at(*P(x, y), lean + deg, k)
        _tripod(s, *F(0, -20), [(lean + deg + a + spin, 17 * k) for a in (-90, 30, 150)], 5, dim(CHROME, 0.35))
        _cabinet(s, F, 0.3)


def _coat_back(s, P):
    """Dos du manteau, pans déchirés."""
    hem = [(-10, -56), (-30, -49), (-43, -32), (-45, -8), (-48, 12), (-55, 34), (-40, 29), (-30, 37), (-14, 30), (0, 36), (16, 30),
           (30, 37), (48, 30), (40, 12), (34, -6), (37, -28), (28, -46), (12, -52)]
    plate(s, [P(*q) for q in hem], UNIFORM, bevel=7, smooth=True, drop=SHADE)


def _coat_front(s, P):
    """Devants ouverts du manteau, plis, boutons de laiton, col relevé."""
    left = [(-14, -50), (-32, -44), (-42, -26), (-42, 0), (-44, 20), (-22, 26), (-9, 4), (-7, -18), (-2, -38)]
    right = [(24, -44), (34, -28), (31, -4), (35, 18), (24, 22), (19, 2), (19, -20)]
    plate(s, [P(*q) for q in left], UNIFORM, bevel=6, dome=0.6, smooth=True, drop=SHADE)
    plate(s, [P(*q) for q in right], UNIFORM, bevel=4, dome=0.5, smooth=True, drop=SHADE)
    for pts in (((-30, 0), (-33, 12), (-36, 22)), ((-20, -4), (-22, 10), (-24, 23)), ((-14, -2), (-14, 8), (-17, 18)), ((27, -8), (28, 6), (30, 18))):
        fold = spline(pts, step=4)
        line(s, INK, *[P(*q) for q in fold])
        line(s, UNIFORM[6], *[P(q[0] - 1, q[1]) for q in fold][:6])
    for i in range(4):
        ball(s, *P(-10 - i * 0.6, -26 + i * 8), 2, 2, BRASS)
    plate(s, [P(-16, -50), P(-6, -62), P(2, -50), P(6, -36), P(-4, -30)], UNIFORM[1:], bevel=3, drop=SHADE)
    plate(s, [P(30, -56), P(36, -46), P(24, -32), P(12, -34), P(22, -44)], UNIFORM[1:], bevel=3, drop=SHADE)


def _controleur(f):
    """Contrôleur fantôme : manteau d'uniforme bâti de tourniquets et de tickets, un tunnel en guise de visage."""
    (bx, by, lean), (hx, hy, nod), (lx, ly, lift), punch, elbow, (hand, dial), spin, train, ribbon = CONTROLEUR[f]
    s = blank()
    P = at(bx, by, lean)
    H = at(*P(hx, hy), lean + nod)
    _hump(s, P, lean, spin)
    _coat_back(s, P)
    _tripod(s, *P(34, -40), ((-50 + spin, 22), (70 + spin, 22), (190 + spin, 22)), 6, dim(CHROME, 0.4))
    x, y = P(30, -36)
    G = _sleeve(s, (x, y), ((x + hand[0]) / 2 + 6, (y + hand[1]) / 2 + 9), hand, 6.5, 4, dim(UNIFORM, 0.25))
    _fist(s, G, 3.6)
    plate(s, [P(-14, -42), P(24, -42), P(26, 2), P(-12, 4)], LINING, bevel=3)
    _ticket_skirt(s, P, (0, 0.5, -1.6, 1.4)[f])
    _cabinet(s, at(*P(8, -16), lean - 1, 1.12))
    _coat_front(s, P)
    _void_face(s, H, train)
    _cap(s, at(*H(lx, ly), lean + nod + lift))
    _pocket_watch(s, hand, dial)
    _ticket_ribbon(s, ribbon)
    _punch(s, *punch)
    G = _sleeve(s, P(-28, -30), elbow, at(*punch[:3])(-28, 0), 9, 5.5)
    _fist(s, G, 5.4)
    _tripod(s, *P(-28, -38), ((-112 + spin, 24), (8 + spin, 20), (128 + spin, 24)), 10)
    s = dissolve(s, 114, 132)
    for x, y, deg in FLYING[f]:
        _ticket(s, at(x, y, deg, 0.9), TICKET, MAGENTA[2])
    out = finish(s)
    if train == 1.0:
        x, y = H(0, 8)
        shine(out, 0.75 * cone(x, y, 14, 34, 48), GOLD[3], 7)
        shine(out, 0.6 * halo(x, y, 25), ORANGE[2], 6)
        _headlights(out, H)
    gold_dust(out, f)
    return fringes(out)


# ---------------------------------------------------------------- L'Anesthésiste

SCRUB = ramp("#0e2430 #12323f #1b5663 #2c8588 #62b9b2 #bfeadf")
PORCELAIN = ramp("#1b4a5c #4f8f9c #9ccbd0 #d3ecea #f2fdf9 #ffffff")
SERUM = [GREEN[0], GREEN[1], GREEN[2], GREEN[3], WHITE]
FLASK = [SCRUB[0], GREEN[0], GREEN[1], GREEN[1], lerp_color(GREEN[1], GREEN[2], 0.5), GREEN[2], GREEN[3]]
BULB = [GOLD[2], GOLD[3], GOLD[4], WHITE]
THIN = [NIGHT[1], STEEL[1], STEEL[3], STEEL[4], WHITE]

# thorax (x, y, angle), tête (dx, dy, angle, humeur), scialytique (x, y, angle, ampoules allumées), balancement de l'abdomen,
# douze bras du plus lointain au plus proche : coude, poignet, angle de l'outil, outil, taille
ANESTHESISTE = [
    ((62, 58, 0), (7, -23, 4, "sourire"), (55, 34, 0, 9), 0, [
        ((36, 27), (24, 13), 175, "crochet", 0.9), ((92, 25), (106, 12), -25, "suture", 0.9),
        ((26, 39), (15, 29), 205, "pince", 0.8), ((100, 37), (112, 29), -20, "crochet", 0.8),
        ((24, 53), (19, 51), 160, "scie", 0.85), ((98, 49), (106, 47), 8, "masque", 1.0),
        ((26, 67), (13, 79), 100, "scalpel", 1.0), ((99, 65), (113, 74), 72, "seringue", 1.0),
        ((32, 79), (22, 97), 95, "foret", 1.0), ((92, 79), (107, 94), 80, "scalpel", 1.0),
        ((42, 87), (38, 103), 80, "pince", 0.8), ((82, 87), (88, 103), 100, "crochet", 0.8)]),
    ((62, 59, 1), (7, -23, 8, "sourire"), (55, 35, 0, 9), 4, [
        ((36, 27), (22, 15), 165, "crochet", 0.9), ((92, 25), (108, 14), -10, "suture", 0.9),
        ((26, 39), (16, 32), 190, "pince", 0.8), ((100, 37), (113, 32), -5, "crochet", 0.8),
        ((24, 53), (19, 54), 150, "scie", 0.85), ((98, 49), (107, 50), 14, "masque", 1.0),
        ((26, 67), (15, 81), 88, "scalpel", 1.0), ((99, 65), (111, 77), 84, "seringue", 1.0),
        ((32, 79), (25, 98), 82, "foret", 1.0), ((92, 79), (104, 96), 92, "scalpel", 1.0),
        ((42, 87), (41, 104), 70, "pince", 0.8), ((82, 87), (86, 104), 112, "crochet", 0.8)]),
    ((50, 60, 12), (13, -21, 2, "gueule"), (42, 34, -8, 9), -72, [
        ((34, 24), (54, 9), -8, "crochet", 1.2), ((28, 36), (18, 22), 215, "pince", 0.8),
        ((74, 18), (93, 13), 14, "seringue", 1.2), ((24, 50), (17, 36), 215, "crochet", 0.8),
        ((24, 64), (19, 68), 165, "scie", 0.8), ((68, 13), (86, 6), 8, "scalpel", 1.2),
        ((84, 34), (94, 34), 14, "scalpel", 1.2), ((24, 76), (15, 86), 110, "scalpel", 0.85),
        ((84, 52), (93, 56), 4, "scie", 1.8), ((32, 86), (24, 101), 100, "foret", 0.9),
        ((78, 70), (90, 79), -4, "scalpel", 1.34), ((42, 92), (40, 105), 80, "pince", 0.8)]),
    ((60, 60, -10), (5, -23, -14, "fendu"), (48, 35, 10, 5), 26, [
        ((32, 33), (26, 18), 235, "crochet", 0.8), ((88, 30), (98, 15), -70, "suture", 0.8),
        ((24, 44), (15, 28), 235, "pince", 0.8), ((98, 42), (112, 25), -50, "crochet", 0.8),
        ((22, 58), (18, 48), 205, "scie", 0.8), ((100, 54), (110, 44), -30, "masque", 0.9),
        ((28, 72), (24, 77), 165, "scalpel", 0.8), ((98, 70), (106, 68), -8, "seringue", 0.75),
        ((32, 84), (23, 91), 150, "foret", 0.9), ((90, 84), (105, 88), 20, "scalpel", 0.8),
        ((44, 92), (33, 104), 130, "pince", 0.8), ((80, 92), (91, 104), 40, "crochet", 0.8)]),
]


def _tool(s, F, kind):
    """Instrument au bout d'un bras, tourné vers +x."""
    if kind == "scalpel":
        lathe(s, F(0, 0), F(10, 0), [(0, 1.9), (1, 1.5)], CHROME)
        plate(s, [F(9, -1.8), F(17, -3.6), F(26, 1.8), F(17, 2.4), F(9, 1.8)], ENAMEL[2:], bevel=1.8)
        line(s, WHITE, F(16, 1.6), F(25, 1.4))
    elif kind == "seringue":
        lathe(s, F(-3, 0), F(2, 0), [(0, 3.2), (0.25, 3.2), (0.3, 1.2), (1, 1.2)], CHROME)
        lathe(s, F(2, 0), F(15, 0), [(0, 3.8), (0.85, 3.8), (1, 1.6)], SERUM)
        line(s, WHITE, F(4, -2), F(11, -2))
        lathe(s, F(15, 0), F(26, 0), [(0, 0.9), (1, 0.4)], CHROME)
    elif kind == "scie":
        rim = [(math.tau * i / 28, 8.2 if i % 2 else 6.4) for i in range(28)]
        plate(s, [F(9 + math.cos(a) * r, math.sin(a) * r) for a, r in rim], CHROME, bevel=2, dome=0.5)
        ball(s, *F(9, 0), 2.6, 2.6, RED)
    elif kind == "pince":
        for side in (-1, 1):
            tube(s, [F(0, 0), F(7, side * 4), F(16, side * 1.2)], [1.4, 1.4, 0.8], CHROME)
    elif kind == "crochet":
        tube(s, [F(0, 0), F(9, 0), F(15, 3), F(13, 8), F(8, 7)], [1.4, 1.4, 1.2, 1, 0.5], CHROME)
    elif kind == "foret":
        lathe(s, F(0, 0), F(6, 0), [(0, 3.4), (1, 2.6)], MACHINE)
        lathe(s, F(6, 0), F(20, 0), [(0, 2.4), (0.2, 1.7), (0.4, 2.2), (0.6, 1.3), (0.75, 1.5), (1, 0.4)], CHROME)
    elif kind == "suture":
        tube(s, [F(0, 0), F(6, -4), F(13, -3), F(16, 3)], [1, 1, 0.8, 0.5], CHROME)
        x, y = F(16, 3)
        line(s, RED[2], *[(x + math.sin(i / 3) * 1.6, y + i) for i in range(20)])
    elif kind == "masque":
        lathe(s, F(-1, 0), F(3, 0), [(0, 2.4), (1, 2.4)], CHROME)
        lathe(s, F(3, 0), F(12, 0), [(0, 3), (0.4, 7), (1, 8.4)], [SCRUB[2], SCRUB[3], SCRUB[4], SCRUB[5], WHITE], lift=0.1)
        lathe(s, F(11, 0), F(14, 0), [(0, 9), (1, 9)], MACHINE)


def _surgeon_arm(s, hub, elbow, wrist, deg, kind, size, shade):
    """Bras chirurgical : deux segments grêles, coude de laiton, poignet, instrument."""
    tones = dim(THIN, shade)
    tube(s, [hub, elbow], [2.4, 1.7], tones, smooth=False, drop=(1, 2, 0.4))
    tube(s, [elbow, wrist], [1.7, 1.3 * size], tones, smooth=False, drop=(1, 2, 0.4))
    ball(s, *elbow, 3, 3, dim(BRASS, shade))
    _tool(s, at(*wrist, deg, size), kind)
    ball(s, *wrist, 2.2 * size, 2.2 * size, dim(ENAMEL, shade))


def _scialytic(s, x, y, deg, lit):
    """Lampe d'opération en auréole : coupole d'émail, neuf ampoules."""
    ball(s, x, y, 33, 31, ENAMEL, deg)
    ball(s, x + 1, y + 1, 29.5, 27.5, [STEEL[0], STEEL[1], STEEL[2], STEEL[1]], deg, line=STEEL[1])
    F = at(x + 1, y + 1, deg)
    for i in range(9):
        a = math.tau * i / 9 - math.pi / 2
        q = F(math.cos(a) * 21.5, math.sin(a) * 20)
        ball(s, *q, 6.8, 6.4, STEEL[1:5])
        ball(s, *q, 5.4, 5, BULB if i < lit else [NIGHT[0], NIGHT[1], NIGHT[3]], line=GOLD[1] if i < lit else INK, lift=0.25)


def _abdomen(s, A):
    """Abdomen de guêpe : seringue où flotte une empreinte, terminée par une longue aiguille."""
    lathe(s, A(0, -6), A(0, 2), [(0, 8), (0.5, 10), (1, 11)], ENAMEL, drop=SHADE)
    lathe(s, A(0, 2), A(0, 27), [(0, 10.5), (0.15, 11.8), (0.7, 11.2), (0.9, 7), (1, 4.6)], FLASK, drop=SHADE)
    lathe(s, A(0, 3), A(0, 6), [(0, 9.6), (1, 9.8)], [NIGHT[0], NIGHT[1], NIGHT[2], STEEL[1]], line=None)
    line(s, GREEN[3], A(-10, 6), A(10, 6))
    soul = [(-1, 13), (2, 14), (3, 18), (1.4, 18), (1, 20), (1, 25), (-1, 21), (-2, 25), (-2.6, 20), (-3, 18), (-4.6, 18), (-4, 14)]
    plate(s, [A(*q) for q in soul], [GREEN[2], GREEN[3], WHITE], bevel=1.2, line=None, lift=0.3)
    ball(s, *A(-1, 10.6), 2.2, 2.5, [GREEN[3], WHITE], line=None, lift=0.3)
    for i in range(4):
        line(s, GREEN[3], A(6 if i % 2 else 4, 10 + i * 3.4), A(9, 10 + i * 3.4))
    line(s, WHITE, A(-9, 8), A(-9, 19))
    line(s, WHITE, A(-8, 8), A(-8, 13))
    lathe(s, A(0, 26), A(0, 33), [(0, 6), (0.35, 6), (0.45, 3.6), (0.75, 3.2), (1, 1.8)], ENAMEL, drop=SHADE)
    lathe(s, A(0, 33), A(0, 46), [(0, 1.6), (1, 0.6)], CHROME)


def _gown(s, P):
    """Casaque chirurgicale drapée sur le thorax, plis, collet de porcelaine et logo HELIA."""
    body = [P(-19, -14), P(0, -19), P(19, -15), P(27, -3), P(23, 9), P(13, 21), P(-12, 22), P(-23, 9), P(-27, -3)]
    plate(s, body, SCRUB, bevel=6, dome=0.7, smooth=True, drop=SHADE)
    for pts in (((-15, -6), (-12, 7), (-8, 20)), ((-5, -2), (-4, 9), (-2, 21)), ((12, -6), (10, 7), (7, 20))):
        curve = spline(pts, step=4)
        line(s, SCRUB[0], *[P(*q) for q in curve])
        line(s, SCRUB[4], *[P(q[0] + 1, q[1]) for q in curve][:7])
    plate(s, [P(-18, -14), P(0, -8), P(19, -15), P(15, -2), P(0, 4), P(-14, -1)], PORCELAIN, bevel=3, drop=SHADE)
    _half_sun(s, *P(2, 14), 4)


def _grin(s, face):
    """Sourire peint d'une pommette à l'autre."""
    u, v = face.u, face.v
    top = 0.36 - 0.62 * u * u
    face.fill(s, (abs(u) < 0.8) & (v > top) & (v < top + 0.29 - 0.41 * u * u), RED[1], line=RED[0])
    face.fill(s, (abs(u) < 0.66) & (v > top + 0.05) & (v < top + 0.24 - 0.44 * u * u), WHITE)
    for t in (-0.48, -0.32, -0.16, 0.0, 0.16, 0.32, 0.48):
        a = 0.36 - 0.62 * t * t
        line(s, PORCELAIN[2], face.P(t, a + 0.07), face.P(t, a + 0.20 - 0.3 * t * t))


def _lens(s, q, r):
    """Œil de robot : orbite noire, optique verte."""
    ball(s, *q, r, r * 1.08, [INK], line=SCRUB[1])
    ball(s, *q, r * 0.62, r * 0.66, [GREEN[1], GREEN[2], GREEN[3]], line=None)
    ball(s, q[0] + 0.5, q[1], r * 0.28, r * 0.3, [WHITE], line=None)


def _needles(s, face, edge, reach, side):
    """Rangée d'aiguilles plantées le long d'une lèvre."""
    for t in (-0.6, -0.4, -0.2, 0.0, 0.2, 0.4, 0.6):
        x, y = face.P(t, edge(t))
        lean = at(x, y, math.degrees(math.atan2(face.s, face.c)) + t * 14)
        lathe(s, (x, y), lean(0, side * reach * (1 - 0.5 * t * t)), [(0, 1.5), (1, 0.4)], ENAMEL[3:], line=None)


def _surgeon_cap(s, H, roll):
    """Calot de bloc et miroir frontal percé."""
    cloth = [H(-18, -6), H(-18, -16), H(-9, -24), H(4, -25), H(15, -17), H(18, -8), H(8, -12), H(-6, -11)]
    plate(s, cloth, SCRUB[1:], bevel=5, dome=0.6, smooth=True, drop=(2, 3, 0.6, SCRUB[3]))
    line(s, INK, *[H(*q) for q in spline([(-17, -14), (-6, -18), (6, -18), (17, -13)])])
    ball(s, *H(6, -17), 6.4, 6.2, ENAMEL[2:], roll, drop=SHADE)
    ball(s, *H(6, -17), 4.6, 4.4, [WHITE, STEEL[5], STEEL[4], STEEL[3], STEEL[2]], roll, line=STEEL[2])
    ball(s, *H(6, -17), 1.3, 1.3, [INK], line=None)


def _surgeon_mask(s, x, y, roll, mood):
    """Masque de porcelaine au sourire peint : intact, décroché en gueule d'aiguilles, ou fendu sur la machine."""
    H = at(x, y, roll)
    shape = dict(rx=17, ry=20.5, yaw=20, jaw=0.24, relief=0.75, nose=0.8, smile=0.8)
    face = Face(x, y, roll=roll, **shape)
    if mood == "gueule":
        chin = Face(*H(1, 17), roll=roll + 7, **shape)
        ball(s, *H(3, 14), 14, 19, [INK], roll, drop=SHADE)
        ball(s, *H(3, 17), 8, 10, [GREEN[0]], roll, line=None)
        ball(s, *H(3, 18), 4.5, 6, [GREEN[1]], roll, line=None)
        chin.skin(s, PORCELAIN, chin.v > 0.44 - 0.5 * chin.u ** 2)
        chin.trace(s, RED[1], *[(t, 0.46 - 0.5 * t * t) for t in (-0.7, -0.35, 0, 0.35, 0.7)])
        _needles(s, chin, lambda t: 0.46 - 0.5 * t * t, 8, -1)
        _needles(s, face, lambda t: 0.26 - 0.5 * t * t, 10, 1)
        face.skin(s, PORCELAIN, face.v < 0.28 - 0.5 * face.u ** 2)
        face.trace(s, RED[1], *[(t, 0.25 - 0.5 * t * t) for t in (-0.8, -0.4, 0, 0.4, 0.8)])
    elif mood == "fendu":
        ball(s, *H(1, 0), 15, 18.5, MACHINE, roll, drop=SHADE)
        for i in range(4):
            line(s, STEEL[2], H(6, 4 + i * 3), H(12 - i, 3 + i * 3))
        edge = face.u < 0.12 + 0.16 * np.sin(face.v * 9.0)
        face.skin(s, PORCELAIN, edge)
    else:
        face.skin(s, PORCELAIN, drop=SHADE)
    if mood != "gueule":
        _grin(s, face)
    if mood == "fendu":
        face.w.lay(s, face.mask & ~edge, face.normal, MACHINE, line=None)
        for i in range(4):
            line(s, STEEL[2 + i % 2], face.P(0.3, 0.3 + i * 0.13), face.P(0.72 - i * 0.05, 0.28 + i * 0.13))
    for side in (-1, 1):
        if mood == "gueule" or (mood == "fendu" and side > 0):
            _lens(s, face.P(side * 0.4, -0.1), 5.2)
            continue
        for dv, tone in ((0, INK), (0.05, INK), (0.1, SCRUB[2])):
            face.trace(s, tone, *[(side * 0.38 + du, v + dv) for du, v in ((-0.2, 0.02), (-0.1, -0.12), (0.08, -0.12), (0.2, 0.02))])
    _surgeon_cap(s, H, roll)


def _anesthesiste(f):
    """Robot chirurgical suspendu : douze bras, scialytique en auréole, masque hilare, abdomen-seringue."""
    (bx, by, lean), (hx, hy, nod, mood), (lx, ly, twist, lit), swing, arms = ANESTHESISTE[f]
    s = blank()
    P = at(bx, by, lean)
    A = at(*P(0, 21), lean + swing)
    tube(s, [(lx - 20, 0), (lx - 14, 9), (lx, ly)], 3, ENAMEL, smooth=False)
    rows = np.array(s)
    rows[:9, :, 3] = rows[:9, :, 3] * np.arange(9)[:, None] / 9  # la suspension se perd dans le noir du plafond
    s = Image.fromarray(rows)
    _scialytic(s, lx, ly, twist, lit)
    for i, (elbow, *rest) in enumerate(arms[:6]):
        _surgeon_arm(s, P(-14 if elbow[0] < bx else 14, -8), elbow, *rest, 0.35 if i < 4 else 0.0)
    for side in (-1, 1):
        tube(s, [P(side * 12, -4), P(side * 29, 12), A(side * 19, 2), A(side * 8, -3)], 1.7, SERUM[:4])
    _abdomen(s, A)
    _gown(s, P)
    for elbow, *rest in arms[6:]:
        _surgeon_arm(s, P(-16 if elbow[0] < bx else 16, 4), elbow, *rest, 0.0)
    _surgeon_mask(s, *P(hx, hy), lean + nod, mood)
    if f == 3:
        for i, (p0, p1) in enumerate((((40, 12), (56, 2)), ((84, 36), (98, 28)), ((66, 90), (80, 100)))):
            bolt(s, p0, p1, CYAN, i)
        shards(s, *P(36, -26), 7, 3, 15, PORCELAIN[2:], 26)
        for i in range(6):
            ball(s, *A(10 + i * 2.4, 18 + i * 3 + hash2d(i, 9) % 4), 1.8, 1.8, SERUM)
    return finish(s, [(lx, ly, 54, GOLD[3], 120 if f == 2 else 85)])


# ---------------------------------------------------------------- Le Chœur

SCREEN = [VIOLET[1], VIOLET[2], VIOLET[3], VIOLET[4], CYAN[4], WHITE]
SCREENS = [SCREEN, [CYAN[0], CYAN[1], NIGHT[4], CYAN[3], CYAN[4], WHITE], [MAGENTA[1], VIOLET[2], MAGENTA[3], MAGENTA[4], WHITE, WHITE]]
VELVET = [INK, VIOLET[0], VIOLET[0], VIOLET[1], VIOLET[2], VIOLET[3]]
PIPE = [NIGHT[0], VIOLET[0], NIGHT[3], STEEL[2], NIGHT[4], STEEL[4], STEEL[5], WHITE]
LIPS = [MAGENTA[0], MAGENTA[1], MAGENTA[2], MAGENTA[3]]

# masques de la foule, du fond vers l'avant : x, y, demi-largeur, lacet au repos, roulis, teinte
CHOIR = [
    (17, 64, 7.5, -35, -18, 1), (109, 62, 7.5, 45, 16, 0), (35, 59, 9.5, -16, -8, 0), (91, 57, 9.5, 34, 10, 2),
    (25, 80, 8.5, -26, -14, 2), (101, 77, 8.5, 40, 14, 1), (39, 97, 7, -12, -8, 0), (88, 95, 7, 34, 10, 0),
    (45, 80, 9, -4, -6, 1), (82, 78, 9, 30, 6, 0), (55, 101, 7.5, 6, -4, 2), (73, 100, 7.5, 26, 4, 1), (64, 85, 9.5, 14, 0, 0),
]
# visage central (x, y, demi-largeur, allongement, roulis), humeur, ouverture des bouches, robe déployée, phase
CHOEUR = [
    ((63, 52, 16, 1.32, 0), "chant", 0.35, 0.0, 0.0),
    ((63, 53, 16, 1.32, 2), "chant", 0.75, 0.05, 1.4),
    ((64, 57, 20, 1.55, 5), "cri", 1.0, 1.0, 0.6),
    ((58, 55, 16, 1.32, -12), "brise", 0.3, 0.35, 2.8),
]


def _pipe(s, F, deg, reach, r, gape, brass):
    """Tuyau d'orgue : fût d'étain ou trompette de laiton, avec une vraie bouche en guise de lumière."""
    if brass:
        lathe(s, F(10, 0), F(reach, 0), [(0, 1.6), (0.65, 2.4), (0.86, 3.8), (1, 7)], BRASS, drop=SHADE)
        ball(s, *F(reach, 0), 2, 6.4, [INK, VIOLET[0]], deg)
        ball(s, *F(reach, 0), 1, 3.6, [CYAN[2], WHITE] if gape == 1 else [VIOLET[1]], deg, line=None)
        return
    lathe(s, F(10, 0), F(reach, 0), [(0, r), (1, r)], PIPE, drop=SHADE)
    ball(s, *F(reach, 0), 1.8, r + 0.6, [INK, VIOLET[0]], deg)
    for t in (reach - 4, reach - 19):
        lathe(s, F(t - 1, 0), F(t + 1, 0), [(0, r + 0.7), (1, r + 0.7)], BRASS, line=None)
    q = F(reach - 11.5, 0)
    ball(s, *q, 2.4 + gape * 1.6, r * 0.95, LIPS, deg)
    ball(s, *q, 0.8 + gape * 1.5, r * 0.62, [INK], deg, line=None)


def _singer(s, x, y, r, yaw, roll, mood, gape, tones=SCREEN, long=1.32):
    """Masque-écran de tragédie : cadre de velours, visage tramé, paupières closes ou orbites vides, bouche en onde sonore."""
    H = at(x, y, roll)
    ball(s, *H(-0.8, -0.8), r * 1.2 + 0.6, r * (long + 0.18) + 0.6, [INK, NIGHT[1], VIOLET[0], VIOLET[1], VIOLET[2]], roll, drop=SHADE)
    face = Face(x, y, r, r * long, yaw, roll, jaw=0.34, relief=1.0, nose=0.9, open_=gape * 0.6)
    face.skin(s, [tones, dim(tones, 0.16)], mat=lambda x, y, t: y.astype(int) % 2)
    face.fill(s, face.v < -0.66 + 0.5 * face.u ** 2, VIOLET[0], line=INK)
    if mood == "eteint":
        face.fill(s, face.v > -9, NIGHT[1])
        line(s, NIGHT[4], face.P(-0.7, 0.05), face.P(0.7, 0.05))
        return face
    for side in (-1, 1):
        ex = side * 0.38
        if mood == "cri":
            face.fill(s, ((face.u - ex) / 0.24) ** 2 + ((face.v + 0.2 + side * (face.u - ex) * -0.5) / 0.17) ** 2 < 1, INK)
            if r > 9:
                ball(s, *face.P(ex + 0.05, -0.17), 1.4, 1.4, [WHITE], line=None)
        else:
            face.trace(s, VIOLET[0], (ex - 0.2, -0.12), (ex, -0.02), (ex + 0.2, -0.12))
        if r > 8.5:
            face.trace(s, VIOLET[1], (side * 0.64, -0.26), (side * 0.4, -0.40), (side * 0.16, -0.48))
    big = mood == "cri" and r > 12
    wide, high, low = (0.5, 0.42, 0.5) if big else (0.2 + 0.12 * gape, 0.10 + 0.24 * gape, 0.5)
    face.fill(s, (face.u / wide) ** 2 + ((face.v - low) / high) ** 2 < 1, INK, line=VIOLET[0])
    for i in range(-4, 5):
        t = i * (2.6 if big else 2.0) / r
        wave = high * (0.35 + 0.5 * abs(math.sin(i * 1.7 + gape * 5))) * math.sqrt(max(0.0, 1 - (t / wide) ** 2))
        if abs(t) < wide * 0.92:
            for du in (0, 1.0 / r) if big else (0,):
                line(s, CYAN[2] if r > 9 else CYAN[3], face.P(t + du, low - wave), face.P(t + du, low + wave))
            if big:
                line(s, WHITE, face.P(t, low - wave * 0.6), face.P(t, low + wave * 0.6))
    return face


def _soloist(s, x, y, r, long, roll, mood, gape):
    """Visage central : bord d'or, larmes d'or ; brisé, il ne reste que la moitié de l'écran."""
    ball(s, *at(x, y, roll)(-r * 0.1, -r * 0.1), r * 1.5, r * (long + 0.42), VELVET, roll, drop=SHADE)
    ball(s, x, y, r * 1.33, r * (long + 0.28), BRASS, roll, line=None)
    face = _singer(s, x, y, r, 20, roll, mood, gape, long=long)
    _half_sun(s, *face.P(0.0, -0.74), r / 7)
    for ex in (-0.44, 0.36):
        face.trace(s, GOLD[2], (ex, 0.06), (ex - 0.05, 0.3), (ex - 0.1 if mood == "cri" else ex, 0.62))
    if mood == "brise":
        rip = ((0.3, -1.0), (-0.02, -0.62), (0.34, -0.4), (0.04, -0.02), (0.3, 0.16), (-0.04, 0.42), (0.22, 0.66), (0.1, 1.0))
        face.fill(s, face.u > np.interp(face.v, *zip(*[(v, u) for u, v in rip])), NIGHT[0], line=INK)
        line(s, WHITE, *[face.P(*q) for q in rip[1:-1]])
        for v, u0, u1, tone in ((-0.44, 0.5, 0.8, CYAN[2]), (-0.12, 0.3, 0.52, MAGENTA[2]), (-0.06, 0.4, 0.9, CYAN[2]),
                                (0.3, 0.3, 0.76, MAGENTA[2]), (0.36, 0.2, 0.5, CYAN[3]), (0.6, 0.4, 0.62, VIOLET[2])):
            line(s, tone, face.P(u0, v), face.P(u1, v))
        shards(s, *face.P(0.9, -0.1), 6, 4, 13, SCREEN[2:], 31)


def _fibre_robe(s, x, y, flare, phase):
    """Robe de fibres optiques : mèches de velours, brins lumineux, un point vif au bout de chacun."""
    locks = 17
    for i in sorted(range(locks), key=lambda i: -abs(i - locks // 2)):
        u = i / (locks - 1) * 2 - 1
        sway = math.sin(phase + i * 1.3) * 3
        rest = (x + u * 48 + sway, 117 - abs(u) * 9 + hash2d(i, 23) % 5)
        a = math.radians(90 - u * 112)
        fan = (x + math.cos(a) * 55, y + 6 + math.sin(a) * 29)
        end = tuple(p + (q - p) * flare for p, q in zip(rest, fan))
        mid = (x + u * 36 - sway, (y + end[1]) / 2 + 5 + flare * 6)
        path = [(x + u * 24, y), mid, end]
        tube(s, path, [4.2, 3.6, 1.2], VELVET, drop=(1, 2, 0.4))
        tone = (CYAN, MAGENTA, VIOLET)[i % 3]
        for k in (-1, 0, 1):
            tip = (end[0] + k * 2.4 + sway * 0.4, end[1] + 4 + hash2d(i, k + 5) % 4 * (1 - flare))
            curve = spline([(path[0][0] + k * 1.6, y), (mid[0] + k * 1.8, mid[1]), tip])
            for j, (p, q) in enumerate(zip(curve, curve[1:])):
                line(s, tone[min(3, j * 4 // len(curve) + (k == 0))], p, q)
            dots(s, WHITE, tip)
            dots(s, tone[3], (tip[0] - 1, tip[1]), (tip[0] + 1, tip[1]), (tip[0], tip[1] + 1))


def _choeur(f):
    """Amas de masques-écrans sous une couronne de tuyaux d'orgue, robe de fibres optiques."""
    (x, y, r, long, roll), mood, gape, flare, phase = CHOEUR[f]
    s = blank()
    for i in sorted(range(11), key=lambda i: abs(i - 5), reverse=True):
        deg = -90 + (i - 5) * 15 + roll * 0.4
        reach = (48, 59, 49, 61, 52, 61, 52, 61, 49, 59, 48)[i] - (2 if f == 1 and i % 2 else 0)
        _pipe(s, at(63, 66, deg), deg, reach, 5, gape, i % 2 == 0 and i != 5)
    _fibre_robe(s, 62, 84, flare, phase)
    for i, (cx, cy, size, yaw, tilt, tint) in enumerate(CHOIR):
        alone = "eteint" if mood == "brise" and i % 3 == 1 else mood
        turned = 34 if mood == "cri" else yaw
        _singer(s, cx + (x - 63) * 0.6, cy + (y - 52) * 0.8, size, turned, tilt + roll * 0.5, alone, gape, SCREENS[tint])
    _soloist(s, x, y, r, long, roll, mood, gape)
    out = finish(s)
    if mood == "cri":
        for k, tone in ((29, WHITE), (37, CYAN[2]), (45, VIOLET[2]), (53, MAGENTA[2])):
            arc = [(x + 3 + math.cos(math.radians(a)) * k, y + 15 + math.sin(math.radians(a)) * k) for a in range(-34, 35, 6)]
            tube(out, arc, 1.4, [tone], smooth=False, line=None)
    return fringes(out if mood != "brise" else glitch(out, 12))


# ---------------------------------------------------------------- ZÉNITH

AUREATE = [lerp_color(GOLD[0], VIOLET[0], 0.6), GOLD[0], GOLD[1], GOLD[2], GOLD[3], GOLD[4], WHITE]
LUX = [GOLD[2], GOLD[3], GOLD[4], WHITE, WHITE]
EMBER = [RUST[0], ORANGE[0], ORANGE[1], ORANGE[2], ORANGE[3]]

# fissure du visage parfait : axe (u, v) et demi-largeur, puis ses branches
RIFT = [(0.20, -0.70, 0.07), (0.40, -0.48, 0.05), (0.24, -0.28, 0.03), (0.44, -0.02, 0.03), (0.34, 0.22, 0.01), (0.52, 0.46, 0.0)]
RIFTS = [[(0.42, -0.44), (0.62, -0.38), (0.76, -0.12)], [(0.36, 0.22), (0.70, 0.12)], [(0.25, -0.24), (0.08, -0.16)]]

# visage (x, y, demi-largeur, roulis, humeur), soleil (x, y, rotation), grand anneau (lacet, tangage, roulis), écart des doigts,
# heures tenues par une main de la couronne, bras tendus vers la proie : épaule, poignet, angle, écart, taille
ZENITH = [
    ((64, 60, 20, 0, "serein"), (64, 60, 0), (0, 70, -8), 17, range(12), []),
    ((64, 61, 20, 0, "serein"), (64, 61, 5), (0, 68, -3), 22, range(12), []),
    ((58, 45, 23, 4, "blanc"), (59, 60, 10), (0, 66, -16), 24, (2, 3, 4, 5, 6, 7, 8), [
        ((70, 40), (98, 24), -12, 24, 1.7), ((74, 88), (98, 103), 14, 24, -1.7), ((66, 66), (101, 63), 2, 26, 1.75)]),
    ((59, 60, 20, -14, "nuit"), (59, 60, -14), (14, 62, 26), 10, (1, 3, 4, 6, 8, 9, 11), []),
]


def _blade(s, F, r0, r1, half, tones):
    """Rayon de la couronne : lame à deux facettes."""
    ox, oy = F(0, 0)
    for side in (-1, 1):
        nx, ny = F(0, side * 0.9)
        plate(s, [F(r0, 0), F(r0, side * half * 0.7), F(r0 + (r1 - r0) * 0.3, side * half), F(r1, 0)], tones, bevel=0.8, dome=0,
              face=(nx - ox, ny - oy), line=INK if side < 0 else None)


def _flame(s, F, r0, r1, half, tones):
    """Rayon ondulé, comme sur les soleils gravés."""
    left, right = [], []
    for i in range(9):
        t = i / 8
        mid, w = math.sin(t * 7) * 1.8 * t, half * (1 - t) ** 0.8
        left.append(F(r0 + (r1 - r0) * t, mid - w))
        right.append(F(r0 + (r1 - r0) * t, mid + w))
    plate(s, left + right[::-1], tones, bevel=1.6)


def _annulus(s, x, y, r0, r1, tones, slope=0.85, **k):
    """Anneau plat vu de face, arêtes adoucies."""
    w = Window((x - r1, x + r1), (y - r1, y + r1), 7)
    dx, dy = w.x - x, w.y - y
    d = np.hypot(dx, dy)
    q = np.clip((2 * d - r0 - r1) / (r1 - r0), -1, 1)
    n = slope * q ** 3 / np.maximum(d, 0.1)
    w.lay(s, (d >= r0) & (d <= r1), (dx * n, dy * n, np.sqrt(1 - (slope * q ** 3) ** 2)), tones, **k)


def _hoop(s, x, y, r, angles, front, tones):
    """Moitié avant ou arrière du grand anneau ; rend les points de l'arc."""
    m = turn(*angles)
    pts = [m @ (math.cos(a) * r, math.sin(a) * r, 0) for a in (math.tau * i / 72 for i in range(72))]
    start = next(i for i in range(72) if (pts[i][2] > 0) == front and (pts[i - 1][2] > 0) != front)
    arc = [(x + p[0], y + p[1]) for p in (pts[(start + i) % 72] for i in range(37))]
    tube(s, arc, 2, tones, smooth=False, drop=SHADE if front else None)
    return arc


def _light_arm(s, shoulder, wrist, deg, spread, size):
    """Bras de lumière : rayon de braise qui blanchit jusqu'à une main aux doigts en griffe, bracelet d'émail."""
    k = abs(size)
    G = at(*wrist, deg, k)
    F = G if size > 0 else (lambda u, v: G(u, -v))
    arm = blank()
    tube(arm, [shoulder, wrist], [1.6, 1.9 * k], [EMBER, AUREATE[2:], LUX], smooth=False, line=None,
         mat=lambda x, y, t: np.minimum(t * 3, 2).astype(int))
    tube(arm, [F(2, 2), F(5, 5.4), F(8, 5.6)], [1.3 * k, 0.6 * k], LUX, line=None)
    for i, reach in enumerate((7, 8.6, 8.2, 6.2)):
        a, lane = math.radians((i - 1.5) * spread), (i - 1.5) * 1.7
        knuckle = (4.5 + math.cos(a) * reach * 0.55, lane + math.sin(a * 1.5) * reach * 0.55)
        tip = (4.5 + reach, knuckle[1] + math.sin(a * 0.4) * reach * 0.45)
        tube(arm, [F(4.5, lane), F(*knuckle), F(*tip)], [1.15 * k, 1.0 * k, 0.55 * k], LUX, line=None)
    ball(arm, *F(3.4, 0), 3.4 * k, 3.1 * k, LUX, deg, line=None)
    line(arm, GOLD[2], F(3, -1.6), F(5.4, 0.4), F(4.6, 2.4))
    lathe(arm, F(-3, 0), F(0.6, 0), [(0, 2.4 * k), (1, 2.9 * k)], ENAMEL)
    stack(s, arm)


def _rift(s, face):
    """Fissure noire frangée de cyan et de magenta : la nuit et la Rémanence percent sous l'or."""
    left, right = [face.P(u - w, v) for u, v, w in RIFT], [face.P(u + w, v) for u, v, w in RIFT]
    line(s, CYAN[2], *[(x - 1, y) for x, y in left])
    line(s, MAGENTA[2], *[(x + 1, y) for x, y in right])
    plate(s, left + right[::-1], [INK], line=None)
    for pts in ([q[:2] for q in RIFT], *RIFTS):
        line(s, INK, *[face.P(*q) for q in pts])


def _golden_face(s, x, y, r, roll, mood):
    """Le visage parfait : or poli, diadème de rayons, paupières closes, fissure noire."""
    H = at(x, y, roll)
    for i in range(7):
        _blade(s, at(*H(0, -r * 0.35), roll - 90 + (i - 3) * 21), r * 0.7, r * (1.5 if i % 2 else 1.34), 2.6, AUREATE[1:])
    shape = dict(rx=r, ry=r * 1.34, yaw=14, roll=roll, jaw=0.36, relief=0.8, nose=0.95)
    if mood == "blanc":
        return _white_smile(s, H, r, shape)
    face = Face(x, y, smile=0.35, **shape)
    face.skin(s, AUREATE, drop=(2, 3, 0.5), lift=0.14, rim=GOLD[4])
    for side in (-1, 1):
        ex = side * 0.38
        for dv, tone in ((0.035, GOLD[0]), (0, AUREATE[0])):
            face.trace(s, tone, (ex - 0.21, -0.12 + dv), (ex, -0.02 + dv), (ex + 0.21, -0.12 + dv))
        face.trace(s, GOLD[1], (side * 0.62, -0.33), (side * 0.42, -0.42), (side * 0.14, -0.34))
    face.trace(s, GOLD[0], (-0.27, 0.46), (-0.1, 0.51), (0, 0.5), (0.1, 0.51), (0.27, 0.46))
    _diadem(s, face)
    if mood == "nuit":
        _night_within(s, face)
    else:
        _rift(s, face)


def _diadem(s, face):
    """Bandeau d'émail et sa lampe frontale."""
    face.skin(s, ENAMEL, abs(face.v + 0.72 - 0.25 * face.u ** 2) < 0.075, lift=0.1)
    ball(s, *face.P(0, -0.72), 3.2, 3.6, [GOLD[2], GOLD[4], WHITE], line=GOLD[0], lift=0.2)


def _white_smile(s, H, r, shape):
    """Attaque : le masque s'ouvre d'une oreille à l'autre sur un cœur blanc, les yeux brûlent."""
    lip = lambda u: 0.28 - 0.6 * u * u
    face, chin = Face(*H(0, 0), smile=1.0, **shape), Face(*H(2, r * 0.82), smile=1.0, **shape)
    ball(s, *H(3, r * 0.72), r * 0.95, r, [INK], drop=SHADE)
    for k, tone in ((0.62, ORANGE[1]), (0.5, GOLD[2]), (0.38, GOLD[4]), (0.26, WHITE)):
        ball(s, *H(4, r * 0.86), r * k * 1.15, r * k, [tone], line=None)
    chin.skin(s, AUREATE, chin.v > lip(chin.u) + 0.1, lift=0.14, rim=GOLD[4])
    for jaw, low, high in ((face, 0.0, 0.17), (chin, -0.05, 0.1)):
        jaw.fill(s, (abs(jaw.u) < 0.82) & (jaw.v > lip(jaw.u) + low) & (jaw.v < lip(jaw.u) + high), GOLD[4], line=INK)
        for t in (-0.7, -0.56, -0.42, -0.28, -0.14, 0.0, 0.14, 0.28, 0.42, 0.56, 0.7):
            line(s, GOLD[0], jaw.P(t, lip(t) + low), jaw.P(t, lip(t) + high))
    face.skin(s, AUREATE, face.v < lip(face.u), lift=0.14, rim=GOLD[4])
    for side in (-1, 1):
        ex = side * 0.38
        eye = ((face.u - ex) / 0.27) ** 2 + ((face.v + 0.16 - side * (face.u - ex) * 0.35) / 0.15) ** 2
        for du, end in ((-0.1, 0.12), (0.03, 0.22), (0.13, 0.04)):
            face.trace(s, GOLD[1], (ex + du - 0.03, -0.1), (ex + du - 0.03, end - 0.6 * ex * ex))
            face.trace(s, ORANGE[2], (ex + du, -0.1), (ex + du, end - 0.6 * ex * ex))
        for size, tone in ((1.75, INK), (0.95, ORANGE[1]), (0.62, GOLD[3]), (0.34, WHITE)):
            face.fill(s, eye < size, tone)
        face.trace(s, GOLD[0], (side * 0.72, -0.44), (side * 0.42, -0.50), (side * 0.12, -0.30))
    _diadem(s, face)


def _night_within(s, face):
    """Touché : la moitié du masque est tombée ; dessous, la nuit, des étoiles et quelqu'un qui compte les secondes."""
    rip = ((0.02, -1.0), (0.22, -0.62), (-0.06, -0.36), (0.16, -0.08), (-0.1, 0.18), (0.14, 0.44), (0.0, 0.7), (0.1, 1.0))
    void = face.u > np.interp(face.v, *zip(*[(v, u) for u, v in rip]))
    face.fill(s, void, INK)
    for dx, tone in ((-1, CYAN[2]), (1, MAGENTA[2]), (0, WHITE)):
        line(s, tone, *[(face.P(*q)[0] + dx, face.P(*q)[1]) for q in rip[1:-1]])
    for i in range(14):
        h = hash2d(i, 57)
        u, v = 0.25 + h % 60 / 100, (h >> 8) % 150 / 100 - 0.8
        if u * u + v * v < 0.8:
            dots(s, (WHITE, CYAN[3], VIOLET[3])[i % 3], face.P(u, v))
    ball(s, *face.P(0.5, -0.06), 3, 1.8, [CYAN[1], CYAN[2], CYAN[3]], line=None)
    ball(s, *face.P(0.5, -0.06), 1, 1, [WHITE], line=None)
    shards(s, *face.P(1.0, -0.3), 8, 5, 24, AUREATE[2:], 3)


def _corona(s, x, y, spin, hot):
    """Couronne : flammes gravées et lames d'or, chauffées à blanc pendant l'attaque."""
    for i in range(24):
        _flame(s, at(x, y, i * 15 + 7.5 + spin), 30, 50 + i % 2 * 3, 4.6, EMBER if hot else dim(EMBER, 0.25))
    for i in range(12):
        _blade(s, at(x, y, i * 30 + 15 + spin), 30, 57, 4.2, AUREATE[2:] if hot else AUREATE[1:6])


def _dial(s, x, y, spin, lamp):
    """Cadran d'émail à douze lampes, ouvert sur un ciel noir."""
    _annulus(s, x, y, 31, 39, ENAMEL, 0.6, drop=SHADE)
    _annulus(s, x, y, 36.5, 39, BRASS, line=GOLD[0])
    _annulus(s, x, y, 30.5, 32.5, BRASS, line=GOLD[0])
    ball(s, x, y, 31, 31, [INK])
    for i in range(12):
        ball(s, *at(x, y, i * 30 + spin)(34.6, 0), 1.7, 1.7, lamp, line=GOLD[1])
        F = at(x, y, i * 30 + 15 + spin)
        line(s, STEEL[2], F(33, 0), F(36, 0))
    for i in range(16):
        h = hash2d(i, 41)
        dots(s, (WHITE, CYAN[3], GOLD[3])[i % 3], at(x, y, h % 360)(23 + (h >> 9) % 7, 0))


def _zenith(f):
    """Soleil-machine : visage d'or au centre d'un cadran dont les douze heures sont des mains de lumière."""
    (x, y, r, roll, mood), (sx, sy, spin), tilt, spread, hours, reaching = ZENITH[f]
    s = blank()
    hot = mood == "blanc"
    _corona(s, sx, sy, spin, hot)
    _hoop(s, sx, sy + 14, 53, tilt, False, dim(ENAMEL, 0.4))
    _dial(s, sx, sy, spin, NIGHT[1:3] if mood == "nuit" else [GOLD[2], GOLD[4], WHITE])
    if not hot:
        _golden_face(s, x, y, r, roll, mood)
    arc = _hoop(s, sx, sy + 14, 53, tilt, True, ENAMEL)
    for i in (5, 18, 31):
        ball(s, *arc[i], 3.4, 3.4, BRASS, drop=SHADE)
        ball(s, *arc[i], 1.6, 1.6, [GOLD[4], WHITE], line=GOLD[1])
    for i in hours:
        F = at(sx, sy, i * 30 + spin)
        _light_arm(s, F(40, 0), F(44, 0), i * 30 + spin, spread, 1 if i % 2 else -1)
    for arm in reaching:
        _light_arm(s, *arm)
    if hot:  # pendant l'attaque, le visage passe devant l'anneau et les bras
        _golden_face(s, x, y, r, roll, mood)
    return finish(s, [(sx, sy, 63, GOLD[2], 90)])


# ---------------------------------------------------------------- Nocturne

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


def _poly(img, pts, col):
    """Polygone rempli comme le faisait Pillow 10 : depuis, Pillow raccourcit la pointe des plumes et l'image changerait."""
    pts = [(int(x), int(y)) for x, y in pts]
    rows, edges = [], []  # lignes (x0, y, x1) ; arêtes (x, y, pente, haut, bas)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        if y0 == y1:
            rows.append((min(x0, x1), y0, max(x0, x1)))
        else:
            edges.append((x0, y0, (x1 - x0) / (y1 - y0), min(y0, y1), max(y0, y1)))
    bottom = max(e[4] for e in edges)

    def cross(edge, y):
        return (y - edge[1]) * edge[2] + edge[0]

    for y in range(min(e[3] for e in edges), bottom + 1):
        xs = []
        for i, e in enumerate(edges):
            if not e[3] <= y <= e[4]:
                continue
            xs.append(cross(e, y))
            if y == e[4] < bottom:
                xs.append(xs[-1])
                continue
            for k, q in enumerate(edges[:min(i, len(xs))]):  # pointe : deux arêtes penchées du même côté
                if e[2] * q[2] > 0 and (y == e[3] == q[3] or y == e[4] == q[4]) and xs[-1] == cross(q, y):
                    near = [cross(n, y - 1 if y == bottom else y + 1) for n in (e, q)]
                    if e[2] > 0:
                        xs[k] = max(near) + 1 if y == bottom else min(near)
                    else:
                        xs[k] = min(near) - 1 if y == bottom else max(near) + 1
                    break
        xs.sort()
        rows += [(math.floor(a + 0.5), y, math.ceil(b - 0.5)) for a, b in zip(xs[::2], xs[1::2])]
    for x0, y, x1 in rows:
        fill_rect(img, x0, y, x1 - x0 + 1, 1, col)


def _soft_glow(img, gx, gy, radius, col, max_alpha):
    """Halo sur le vide, plus plein que celui d'art_common ; Nocturne garde son dessin d'origine."""
    for y in range(int(gy - radius - 1), int(gy + radius + 2)):
        for x in range(int(gx - radius - 1), int(gx + radius + 2)):
            if not (0 <= x < img.width and 0 <= y < img.height) or img.getpixel((x, y))[3] > 0:
                continue
            d = math.hypot(x + 0.5 - gx, y + 0.5 - gy)
            if d <= radius:
                a = int(max_alpha * (1.0 - d / radius) ** 0.8)
                if a > 8:
                    img.putpixel((x, y), (col[0], col[1], col[2], a))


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
    """Point d'une courbe de Bézier quadratique."""
    u = 1.0 - t
    return (u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0], u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1])


def _rot(p, o, deg):
    """Point tourné autour de « o »."""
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
    """Tracé brisé d'une fissure."""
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
    """Pixels traversés par une ligne brisée."""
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


def _nocturne(f):
    """Corbeau-spectre au masque d'os, fissuré d'aube."""
    s = blank()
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
        _soft_glow(out, ex, ey, 9 if f == 2 else 6, EYE_GLOW, 150 if f == 2 else 90)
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


BOSSES = {
    "collecteur": _collecteur,
    "controleur": _controleur,
    "anesthesiste": _anesthesiste,
    "choeur": _choeur,
    "zenith": _zenith,
    "nocturne": _nocturne,
}


def build_all(root: str) -> None:
    """Écrit assets/enemies/enemy_<id>.png pour les six boss."""
    out = os.path.join(root, "assets", "enemies")
    os.makedirs(out, exist_ok=True)
    for name, draw in BOSSES.items():
        strip([draw(f) for f in range(4)], NW, NW).save(os.path.join(out, f"enemy_{name}.png"))


if __name__ == "__main__":
    build_all(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
