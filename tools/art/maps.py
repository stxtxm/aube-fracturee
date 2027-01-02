"""Quartiers vus du dessus : lit data/maps/<id>.json et construit chaque lieu en 3D, case par case.

Le JSON donne les volumes et les sols, le thème du quartier donne leur aspect et leur lumière.
Les obstacles isolés (« tree ») et les décors sont des images à part : voir props.py.
"""
import json
import math
import os

import bpy
import numpy as np
from kit import DEPTH, ROOT, TALL, Builder, Nodes, add, light, mat, move, render, reset, rng, text, top_camera, turn
from props import conteneur

SOLID = ("wall", "roof", "door")
SIDES = ((-1, 0), (1, 0), (0, -1), (0, 1))
WALL = 2 * TALL  # un mur intérieur occupe deux cases à l'écran
MARGIN = 6  # rangées dessinées au-delà du haut et du bas (map_view.gd › OVERSCAN)


def ground(y, z=0.0):
    """Ordonnée 3D d'une ligne de l'écran, pour un point à la hauteur z."""
    return -(y + z / TALL) * DEPTH


class Town:
    """Une carte en 3D."""

    def __init__(self, map_id):
        with open(os.path.join(ROOT, "data/maps", map_id + ".json"), encoding="utf-8") as handle:
            self.data = json.load(handle)
        self.id, self.margin, self.b = map_id, MARGIN, Builder()
        rows, legend = self.data["rows"], self.data["legend"]
        self.grid = [[legend.get(ch, "grass") for ch in row] for row in rows]
        self.width, self.height = len(rows[0]), len(rows)
        for y in range(1, self.height - 1):  # bout de mur au bord d'un passage : on voit sa face
            for x in range(self.width):
                if self.grid[y][x] == "roof" and self.grid[y + 1][x] not in SOLID:
                    self.grid[y][x] = self.grid[y - 1][x] = "wall"
        self.tall = {(x, y) for x, y in self.cells("tall") if 0 <= y < self.height}
        base = [list(row) for row in self.grid]
        for x, y in self.cells("tree", "tall"):  # obstacles et plantes sont posés sur le sol d'à côté
            if 0 <= y < self.height:
                around = [self.tile(x + dx * d, y + dy * d) for d in range(1, 9) for dx, dy in SIDES]
                base[y][x] = next((kind for kind in around if kind in ("sand", "grass")), "grass")
        self.grid = base

    def tile(self, x, y):
        """Tuile d'une case ; hors de la carte, le bord se prolonge."""
        return self.grid[min(max(y, 0), self.height - 1)][min(max(x, 0), self.width - 1)]

    def cells(self, *kinds):
        for y in range(-self.margin, self.height + self.margin):
            for x in range(self.width):
                if self.tile(x, y) in kinds:
                    yield x, y

    def buildings(self):
        """Blocs de toits et de murs : (x0, x1, haut du toit, bas du toit, base du mur)."""
        seen = set()
        for x, y in self.cells(*SOLID):
            if (x, y) in seen:
                continue
            x1 = x
            while x1 < self.width and self.tile(x1, y) in SOLID and (x1, y) not in seen:
                x1 += 1
            y1, kinds = y, []
            while y1 < self.height + self.margin and all(self.tile(k, y1) in SOLID for k in range(x, x1)):
                roof = self.tile(x, y1) == "roof"
                if roof and kinds and not kinds[-1]:
                    break  # un nouveau toit commence sous la façade du précédent
                kinds.append(roof)
                y1 += 1
            seen.update((i, j) for i in range(x, x1) for j in range(y, y1))
            yield x, x1, y, y + sum(kinds), y1

    def runs(self):
        """Pans de mur d'un lieu clos : (x0, x1, ligne de sol à leur pied)."""
        for y in range(self.height):
            x = 0
            while x < self.width:
                x0 = x
                while x < self.width and self.tile(x, y) == "wall" and self.tile(x, y + 1) not in SOLID:
                    x += 1
                if x > x0:
                    yield x0, x, y + 1
                x += x == x0

    def zone(self, x, y):
        for z in self.data["zones"]:
            x0, y0, w, h = z["rect"]
            if x0 <= x < x0 + w and y0 <= y < y0 + h:
                return z["id"]
        return ""


# --- Matières de sol -----------------------------------------------------------

def masks(t):
    """Image calée sur la carte : rouge au pied des façades, vert dans les zones d'ombre, bleu près des chemins."""
    k, rows = 4, t.height + 2 * t.margin
    grid = np.zeros((rows, t.width, 4), np.float32)
    for y in range(rows):
        for x in range(t.width):
            kind, line = t.tile(x, y - t.margin), y - t.margin
            near = [d for d in (1, 2, 3) if t.tile(x, line - d) in ("wall", "door")]
            grid[y, x] = (0 if kind in SOLID or not near else 1.1 - near[0] * 0.3, (x, line) in t.tall, kind in ("path", "door"), 1)
    grid = blur(grid.repeat(k, 0).repeat(k, 1), 5)
    image = bpy.data.images.new("masques", t.width * k, rows * k, float_buffer=True)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set(grid[::-1].astype(np.float32).ravel())
    return image


def blur(field, radius):
    """Flou gaussien, bords prolongés."""
    kernel = np.exp(-np.linspace(-2, 2, 2 * radius + 1) ** 2)
    for axis in (0, 1):
        pad = [(radius, radius) if a == axis else (0, 0) for a in range(field.ndim)]
        field = np.apply_along_axis(np.convolve, axis, np.pad(field, pad, "edge"), kernel / kernel.sum(), "valid")
    return field


class Ground(Nodes):
    """Matière de sol qui connaît la carte (voir masks)."""

    def __init__(self, t, name):
        super().__init__(name)
        rows = t.height + 2 * t.margin
        at = self("VectorMath", {"operation": "MULTIPLY_ADD"}, _0=self("NewGeometry").outputs["Position"], _1=(1 / t.width, 1 / (rows * DEPTH), 0),
                  _2=(0, (t.height + t.margin) / rows, 0))
        image = bpy.data.images.get("masques") or masks(t)
        axes = self("SeparateColor", Color=self("TexImage", {"image": image, "interpolation": "Cubic", "extension": "EXTEND"}, Vector=at))
        self.foot, self.dark, self.way = axes.outputs[0], axes.outputs[1], axes.outputs[2]

    def smooth(self, value, low, high):
        return self("MapRange", {"interpolation_type": "SMOOTHSTEP"}, Value=value, _1=low, _2=high).outputs[0]

    def grid(self, w, h, bond=False):
        """Carrelage de w × h cases : (colonne, rangée, distance au joint)."""
        axes = self("SeparateXYZ", Vector=self.position((1 / w, 1 / (h * DEPTH), 0)))
        row, across = self.math("FLOOR", axes.outputs[1]), axes.outputs[0]
        if bond:
            across = self.math("ADD", across, self.math("MULTIPLY", self.math("FLOORED_MODULO", row, 2.0), 0.5))
        edges = [self.math("MULTIPLY", self.math("SUBTRACT", 0.5, self.math("ABSOLUTE", self.math("SUBTRACT", self.math("FRACT", part), 0.5))), size)
                 for part, size in ((across, w), (axes.outputs[1], h))]
        return self.math("FLOOR", across), row, self.math("MINIMUM", *edges)


def tiles(t, name, base, joint, size=(1, 1), tone=0.12, rough=0.4, wet=0.0, bond=False, gap=0.022, second=None, mixed=False, vein=None, dirt=0.3, bump=0.3, way=0.0):
    """Sol carrelé : chaque carreau a sa nuance ; joints creusés, flaques, veines et saleté en option.
    `second` : autre couleur, en damier ou au hasard (`mixed`). `way` : éclaircit près des chemins."""
    n = Ground(t, name)
    column, row, edge = n.grid(*size, bond)
    random = n("TexWhiteNoise", {"noise_dimensions": "2D"}, Vector=n("CombineXYZ", X=column, Y=row))
    color = base
    if second:
        pick = n.math("GREATER_THAN", random.outputs["Value"], 0.6) if mixed else n.math("FLOORED_MODULO", n.math("ADD", column, row), 2.0)
        color = n.mix(pick, base, second)
    grain = n("TexNoise", Vector=n.position(), Scale=6.0, Detail=7.0, Roughness=0.62)
    stain = n("TexNoise", Vector=n.position((1, 1 / DEPTH, 0)), Scale=0.9, Detail=5.0, Roughness=0.6)
    if vein:
        shift = n("VectorMath", {"operation": "MULTIPLY_ADD"}, _0=random.outputs["Color"], _1=(9, 9, 9), _2=n.position())
        marble = n("TexNoise", Vector=shift, Scale=0.8, Detail=8.0, Roughness=0.55, Distortion=1.6)
        line = n.ramp(n.math("ABSOLUTE", n.math("SUBTRACT", marble, 0.5)), (0.0, 1.0), (0.03, 0.0))
        color = n.mix(n.math("MULTIPLY", line, 0.35), color, vein)
    lift = n.math("MULTIPLY", n.math("SUBTRACT", random.outputs["Value"], 0.5), tone * 2)
    lift = n.math("ADD", lift, n.math("MULTIPLY", n.math("SUBTRACT", grain, 0.5), 0.3))
    lift = n.math("SUBTRACT", lift, n.math("MULTIPLY", n.smooth(stain, 0.5, 0.75), dirt))
    lift = n.math("SUBTRACT", lift, n.math("MULTIPLY", n.dark, 0.35))
    lift = n.math("ADD", lift, n.math("MULTIPLY", n.way, way))
    color = n("HueSaturation", Value=n.math("ADD", 1.0, lift), Color=color)
    seam = n("MapRange", {"interpolation_type": "SMOOTHSTEP"}, Value=edge, _1=gap * 0.4, _2=gap, _3=1.0, _4=0.0)
    color = n.mix(seam, color, joint)
    height = n.math("SUBTRACT", n.math("MULTIPLY", grain, 0.35), n.math("MULTIPLY", seam, 0.8))
    shine = rough
    if wet:
        pool = n("TexNoise", Vector=n.position((1, 1 / DEPTH, 0)), Scale=0.62, Detail=2.0, Roughness=0.4, Distortion=0.3)
        level = n.math("ADD", pool, n.math("MULTIPLY", n.foot, 0.3))
        water = n.smooth(level, 0.84 - wet * 0.14, 0.9 - wet * 0.14)
        color = n.mix(n.math("MULTIPLY", water, 0.35), color, "#0a0d16")
        shine = n.math("ADD", rough, n.math("MULTIPLY", water, 0.03 - rough))
        height = n.math("MULTIPLY", height, n.math("SUBTRACT", 1.0, water))
    return n.done(Base_Color=color, Roughness=shine, Emission_Color="#6a3cff", Emission_Strength=n.math("MULTIPLY", n.math("MULTIPLY", n.dark, n.smooth(stain, 0.3, 0.7)), 0.16), Normal=n("Bump", Strength=bump, Distance=0.05, Height=height))


def sea(name, color, rough=0.05, scale=1.6, force=0.35):
    n = Nodes(name)
    wave = n("TexNoise", Vector=n.position((1, 1.6, 1)), Scale=scale, Detail=4.0, Roughness=0.55, Distortion=0.6)
    return n.done(Base_Color=color, Roughness=rough, Normal=n("Bump", Strength=force, Distance=0.12, Height=wave))


# --- Éléments communs -------------------------------------------------------------

def lay(t, material, *kinds, z=0.0, low=-0.4):
    for x, y in t.cells(*kinds):
        t.b.box(material, x, x + 1, ground(y + 1), ground(y), low, z, 0)


def border(t, kind, material, inset, width, z0, z1, dashes=None, near=None):
    """Liseré le long du bord des cases `kind`, à `inset` du bord. `near` : seulement face à ces tuiles."""
    b = t.b
    for x, y in t.cells(kind):
        for dx, dy in SIDES:
            other = t.tile(x + dx, y + dy)
            if other == kind or (near and other not in near) or (not near and other == "door") or not -t.margin <= y + dy < t.height + t.margin:
                continue
            spans = dashes
            if not spans:  # les coins se rejoignent
                start, end = 0.0, 1.0
                for side in (-1, 1):
                    px, py = (x, y + side) if dx else (x + side, y)
                    if t.tile(px, py) != kind:
                        reach = -inset + width / 2
                    elif t.tile(px + dx, py + dy) == kind:
                        reach = inset + width / 2
                    else:
                        reach = 0.0
                    start, end = (start - reach, end) if side < 0 else (start, end + reach)
                spans = ((start, end),)
            for a, c in spans:
                if dx:
                    e = x + 0.5 + dx * (0.5 - inset)
                    b.box(material, e - width / 2, e + width / 2, ground(y + c), ground(y + a), z0, z1, 0)
                else:
                    e = y + 0.5 + dy * (0.5 - inset)
                    b.box(material, x + a, x + c, ground(e + width / 2), ground(e - width / 2), z0, z1 + 0.001, 0)


def basin(t, water, wall, rim, depth=0.9):
    """Plan d'eau ou fosse en contrebas, avec son bord."""
    for x, y in t.cells("water"):
        t.b.box(water, x, x + 1, ground(y + (1 if t.tile(x, y + 1) == "water" else 2)), ground(y), -depth - 0.5, -depth, 0)
        if t.tile(x, y - 1) != "water":
            t.b.box(wall, x, x + 1, ground(y) + 0.02, ground(y) + 0.2, -depth - 0.5, -0.02, 0)
    border(t, "water", rim, -0.06, 0.14, -0.36, 0.06)  # un peu devant le sol et le mur : des faces confondues donnent du noir


def shadow_weeds(t):
    """Zone d'ombre : touffes violettes aux bourgeons luisants, là où se cachent les ennemis."""
    b, tones, bud = t.b, [mat(c, 0.55) for c in ("#241a46", "#35276a", "#4d3a94", "#6a52c0")], mat("#9a5cff", glow=2.6)
    for x, y in t.tall:
        r = rng(t.id, "ombre", x, y)
        for _ in range(5):
            px, py = x + r.uniform(0.1, 0.9), ground(y + r.uniform(0.1, 0.95))
            for _ in range(9):
                a, h, reach, w = r.uniform(0, math.tau), r.uniform(0.22, 0.62), r.uniform(0.05, 0.3), r.uniform(0.03, 0.05)
                c, s = math.cos(a), math.sin(a)
                spine = [(px + c * reach * u * u, py + s * reach * u * u, h * (u - 0.25 * u * u) / 0.75) for u in (0, 0.4, 0.75, 1)]
                blade = [(qx + side * w * k, qy, qz) for (qx, qy, qz), k in zip(spine, (0.6, 1, 0.6, 0)) for side in (-1, 1)]
                b._push(r.choice(tones), blade, [(0, 1, 3, 2), (2, 3, 5, 4), (4, 5, 7, 6)])
                if r.random() < 0.16:
                    b.sphere(bud, *spine[-1], 0.034, 6, 8)


def interior(t, top, trim, line, wall):
    """Lieu clos : la masse entre les pièces est vue en coupe, les murs font face à la caméra."""
    b = t.b
    for x, y in t.cells("roof"):
        b.box(top, x, x + 1, ground(y + 3), ground(y + 2), -0.4, WALL, 0)
        for dx, dy in SIDES:
            if t.tile(x + dx, y + dy) == "roof":
                continue
            if dx:
                e, short = x + (dx > 0), [0.01 * (t.tile(x, y + d) != "roof") for d in (1, -1)]  # en retrait aux coins (voir basin)
                b.box(trim, min(e, e - dx * 0.1), max(e, e - dx * 0.1), ground(y + 3) + short[0], ground(y + 2) - short[1], WALL - 0.02, WALL + 0.049, 0)
            else:
                e = ground(y + 2 + (dy > 0))
                b.box(trim, x, x + 1, min(e - 0.005, e + dy * 0.14), max(e, e + dy * 0.14), WALL - 0.02, WALL + 0.05, 0)
                if dy > 0:
                    b.box(line, x, x + 1, e - 0.07, e - 0.05, WALL - 0.13, WALL - 0.09, 0)
    for x0, x1, base in t.runs():
        wall(t, x0, x1, ground(base), rng(t.id, "mur", x0, base))


def lamp(x, y, color, power, size=3.0, z=4.4):
    """Lumière douce tombant du plafond (elle n'est pas dessinée)."""
    light("AREA", (x, ground(y), z), color, power, size)


def spots(t, color, power, every, inset=0.3):
    """Spots encastrés le long des chemins : des flaques de lumière à suivre."""
    for x, y in t.cells("path"):
        for dx, dy in SIDES:
            if t.tile(x + dx, y + dy) not in ("path", "door", "water") and (y if dx else x) % every == (2 if dx + dy > 0 else 2 + every // 2):
                px, py = x + 0.5 + dx * (0.5 + inset), y + 0.5 + dy * (0.5 + inset)
                t.b.cylinder(mat("#d9dce6", 0.3, 0.6), px, ground(py), 0, 0.05, 0.13, sides=20)
                t.b.cylinder(mat(color, glow=10), px, ground(py), 0.05, 0.06, 0.09, sides=20)
                light("POINT", (px, ground(py), 0.9), color, power, 0.3)


def frame(b, material, x0, x1, y0, y1, z0, z1, width):
    for a, c, d, e in ((x0, x1, z0, z0 + width), (x0, x1, z1 - width, z1), (x0, x0 + width, z0 + width, z1 - width), (x1 - width, x1, z0 + width, z1 - width)):
        b.box(material, a, c, y0, y1, d, e, 0.008)


def helia(b, x, y, z, radius, strength=6.0):
    """Logo d'HELIA : un soleil doré."""
    gold = mat("#ffb43a", glow=strength)
    b.sphere(gold, x, y, z, 1, 14, 24, (radius * 0.52, 0.03, radius * 0.52))
    for q in range(12):
        a = math.tau * q / 12
        c, s = math.cos(a), math.sin(a)
        b.limb(gold, [(x + c * radius * 0.66, y, z + s * radius * 0.66), (x + c * radius, y, z + s * radius)], [radius * 0.055, radius * 0.02], 6, 1)


# --- Les Néons -------------------------------------------------------------------

NEON = ["#ff3fa4", "#21d4ff", "#ffb13b", "#8b5cff", "#35f0a0"]
SIGNS = ["BAR", "HÔTEL", "NUIT", "24/7", "RÊVES", "CAFÉ", "RAMEN", "TABAC", "CINÉ", "JEUX", "KARAOKÉ", "PRESSING", "LIBRAIRIE", "FLEURS"]
FACADES = ["#5d5470", "#4a5a70", "#6b5560", "#4f6468", "#75645a", "#565274"]


def neons(t):
    b = t.b
    lay(t, tiles(t, "trottoir", "#6a6c7c", "#262937", (1, 1), 0.1, 0.42, 0.75, way=0.1), "grass", "flower", "sign", *SOLID)
    lay(t, tiles(t, "place", "#8a8796", "#a8823f", (2, 2), 0.06, 0.3, 0.55, second="#7a7a8e", gap=0.03, dirt=0.18, bump=0.15), "sand", z=0.03)
    lay(t, tiles(t, "voie", "#8d92a6", "#4b5064", (1, 0.5), 0.07, 0.34, 0.35, True, dirt=0.18), "path", z=0.02)
    curb = mat("#a6abc0", 0.5)
    border(t, "path", curb, 0.05, 0.1, 0, 0.05)
    border(t, "path", mat("#39d8ff", glow=6), 0.05, 0.035, 0.045, 0.06, ((0.1, 0.4), (0.6, 0.9)))
    basin(t, sea("canal", "#1d5468", force=0.6), mat("#3a4058", 0.8), curb)
    sun_inlay(b, 28, 19, 3.5)
    spots(t, "#ffc27a", 60, 8)
    for x0, x1, top, mid, base in t.buildings():
        tower(t, x0, x1, top, mid, base)
    shadow_weeds(t)
    for x, y in t.cells("flower"):
        street_detail(t, x, y)


def sun_inlay(b, x, y, radius, z=0.034):
    """Soleil de laiton incrusté dans le sol, souvenir de la ville d'avant."""
    brass = mat("#d9a648", 0.3, 0.8)

    def at(a, s):
        return x + math.cos(a) * s, ground(y + math.sin(a) * s), z
    for s in (radius, radius * 0.88):
        for q in range(72):
            a, c = math.tau * q / 72, math.tau * (q + 1) / 72
            b.quad(brass, at(a, s), at(c, s), at(c, s + 0.06), at(a, s + 0.06))
    for q in range(16):
        a = math.tau * q / 16
        b._push(brass, [at(a - 0.1, radius * 0.42), at(a, radius * (0.75 if q % 2 else 0.84)), at(a + 0.1, radius * 0.42)], [(0, 1, 2)])


def tower(t, x0, x1, top, mid, base):
    """Immeuble : façade vers la caméra (rangées de murs), toit-terrasse derrière."""
    b, r = t.b, rng(t.id, x0, top)
    floors = base - mid
    height = max(floors, 2) * TALL
    front = ground(mid, height) if floors == 0 else ground(base)
    back = ground(top, height)
    trim = mat("#8f93a8", 0.45, 0.2)
    b.box(mat(r.choice(FACADES), 0.75), x0 + 0.04, x1 - 0.04, front + 0.12, back, -0.2, height - 0.15, 0.03)
    b.box(mat(r.choice(["#3c4154", "#474152", "#384852"]), 0.8), x0 + 0.04, x1 - 0.04, front + 0.12, back, height - 0.15, height - 0.1, 0)
    for y0, y1 in ((front + 0.06, front + 0.24), (back - 0.14, back)):
        b.box(trim, x0 + 0.02, x1 - 0.02, y0, y1, height - 0.2, height + 0.1, 0.03)
    for xa in (x0 + 0.02, x1 - 0.16):
        b.box(trim, xa, xa + 0.14, front + 0.07, back - 0.01, height - 0.2, height + 0.099, 0.03)
    rooftop(t, x0, x1, front, back, height, r)
    if floors == 0:
        return
    for k in range(1, floors):
        b.box(trim, x0 + 0.02, x1 - 0.02, front + 0.02, front + 0.2, k * TALL - 0.07, k * TALL + 0.05, 0.02)
    neon = r.choice(NEON)
    b.box(mat(neon, glow=7), x0 + 0.1, x1 - 0.1, front + 0.0, front + 0.04, TALL + 0.055, TALL + 0.085, 0)
    sign_done = False
    for x in range(x0, x1):
        for k in range(floors):
            if t.tile(x, base - 1 - k) == "door":
                door(t, x, front, neon)
            elif k == 0:
                kind = r.random()
                (shop_window if kind < 0.46 else shutter if kind < 0.72 else service_wall)(t, x, front, r)
            else:
                window(t, x, front, k * TALL, r)
        if not sign_done and x1 - x0 >= 5 and x - x0 >= 1 and r.random() < 0.45:
            sign_done = True
            hanging_sign(t, x + 0.5, front, r)


def window(t, x, front, z, r):
    b = t.b
    dark, sill = mat("#171a26", 0.4, 0.4), mat("#8a8fa6", 0.5)
    lit = r.random()
    glass = mat("#16253a", 0.08, 0.2)
    if lit < 0.4:
        glass = mat(r.choice(["#ffb869", "#ffcf8f", "#ff9d5c"]), glow=r.choice([1.6, 2.2, 3.0]))
    elif lit < 0.54:
        glass = mat(r.choice(["#4fc7ff", "#8fa8ff", "#ff6fc0"]), glow=r.choice([1.0, 1.8]))
    b.box(dark, x + 0.13, x + 0.87, front + 0.04, front + 0.16, z + 0.28, z + 1.16, 0.02)
    b.box(glass, x + 0.17, x + 0.83, front + 0.02, front + 0.1, z + 0.32, z + 1.12, 0)
    b.box(dark, x + 0.48, x + 0.52, front - 0.0, front + 0.06, z + 0.3, z + 1.14, 0.005)
    b.box(sill, x + 0.08, x + 0.92, front - 0.06, front + 0.14, z + 0.2, z + 0.28, 0.015)
    if lit < 0.4 and r.random() < 0.6:
        drop = r.uniform(0.25, 0.6)
        b.box(mat("#4a3540", 0.8), x + 0.17, x + 0.83, front + 0.0, front + 0.04, z + 1.12 - drop, z + 1.12, 0)
    extra = r.random()
    if extra < 0.24:
        b.box(mat("#b6bccd", 0.45, 0.1), x + 0.25, x + 0.75, front - 0.24, front + 0.02, z + 0.02, z + 0.32, 0.025)
        with b.within(move(x + 0.42, front - 0.24, z + 0.17), turn("X", 90)):
            b.cylinder(mat("#20242f", 0.5), 0, 0, 0, 0.012, 0.1, sides=14)
    elif extra < 0.42:  # jardinière
        b.box(mat("#6a4a3a", 0.8), x + 0.16, x + 0.84, front - 0.16, front - 0.02, z + 0.28, z + 0.4, 0.02)
        for _ in range(14):
            b.sphere(mat(r.choice(["#3f8f5a", "#2f7a4c", "#ff8ad0", "#56a868"]), 0.8), x + r.uniform(0.2, 0.8), front - r.uniform(0.04, 0.16), z + r.uniform(0.4, 0.52), 0.05, 5, 7)


def shop_window(t, x, front, r):
    b = t.b
    color = r.choice(["#ffb35c", "#ffd9a0", "#ff8fc5", "#58d6ff", "#ffc06a"])
    b.box(mat("#171a26", 0.4, 0.4), x + 0.05, x + 0.95, front + 0.03, front + 0.14, 0.1, 1.12, 0.02)
    b.box(mat(color, glow=2.6), x + 0.1, x + 0.9, front + 0.02, front + 0.08, 0.18, 1.06, 0)
    for k in range(3):
        h = r.uniform(0.18, 0.5)
        b.box(mat(r.choice(["#5a3540", "#2f4a5a", "#6a5030"]), 0.7), x + 0.14 + k * 0.25, x + 0.3 + k * 0.25, front - 0.01, front + 0.02, 0.18, 0.18 + h, 0.02)
    b.box(mat("#171a26", 0.4, 0.4), x + 0.49, x + 0.51, front - 0.01, front + 0.05, 0.14, 1.1, 0)
    a, c = r.choice([("#d8335e", "#f4e6e0"), ("#2f8fb0", "#f0f4f4"), ("#e8932c", "#fff0d8"), ("#7a55c8", "#efe6ff")])
    y0, y1, z0, z1 = front - 0.32, front + 0.06, 1.04, 1.32
    for q in range(6):
        xa, xb = x + 0.02 + q * 0.16, x + 0.02 + (q + 1) * 0.16
        b._push(mat(c if q % 2 else a, 0.75), [(xa, y1, z1), (xb, y1, z1), (xb, y0, z0), (xa, y0, z0), (xa, y0, z0 - 0.1), (xb, y0, z0 - 0.1)], [(0, 1, 2, 3), (3, 2, 5, 4)])
    light("AREA", (x + 0.5, front - 0.25, 0.65), color, 14, (0.8, 0.8), (math.radians(65), 0, 0))


def shutter(t, x, front, r):
    b = t.b
    steel = mat(r.choice(["#8a92a8", "#7685a0", "#9a8f9c"]), 0.45, 0.4)
    for k in range(9):
        b.box(steel, x + 0.08, x + 0.92, front + 0.05, front + 0.14, 0.06 + k * 0.118, 0.17 + k * 0.118, 0.025)
    b.box(mat("#3a3f52", 0.5, 0.4), x + 0.03, x + 0.97, front - 0.04, front + 0.16, 1.12, 1.3, 0.03)
    if r.random() < 0.5:  # graffiti
        paint, z = mat(r.choice(["#ff4fb0", "#2fe6ff", "#a9ff3a", "#ffc457"]), 0.6), r.uniform(0.35, 0.7)
        b.limb(paint, [(x + 0.2, front + 0.04, z), (x + 0.35, front + 0.04, z + 0.25), (x + 0.5, front + 0.04, z - 0.05), (x + 0.65, front + 0.04, z + 0.25), (x + 0.8, front + 0.04, z)], [0.03] * 5, 6, 4)


def service_wall(t, x, front, r):
    b = t.b
    for k in range(r.randint(1, 3)):
        px = x + 0.2 + k * 0.13
        b.tube(mat("#a3aac0", 0.35, 0.6), [(px, front + 0.05, 0), (px, front + 0.05, TALL - 0.06)], 0.035, 8)
    if r.random() < 0.5:
        b.box(mat("#55607a", 0.5, 0.3), x + 0.6, x + 0.9, front + 0.02, front + 0.14, 0.45, 0.95, 0.02)
        b.box(mat("#35f0a0", glow=8), x + 0.66, x + 0.7, front + 0.0, front + 0.03, 0.85, 0.89, 0)
    else:  # affiche
        b.box(mat(r.choice(["#ffb43a", "#ff6fb5", "#4fc7ff"]), 0.6, glow=0.5), x + 0.56, x + 0.94, front + 0.09, front + 0.13, 0.4, 1.0, 0.005)


def door(t, x, front, neon):
    b = t.b
    b.box(mat("#171a26", 0.5, 0.3), x + 0.08, x + 0.92, front + 0.02, front + 0.15, 0, 1.28, 0.02)
    b.box(mat("#5a6788", 0.35, 0.4), x + 0.18, x + 0.82, front + 0.0, front + 0.06, 0.02, 1.14, 0.02)
    b.box(mat("#ffd9a0", glow=2.6), x + 0.3, x + 0.7, front - 0.01, front + 0.02, 0.62, 1.02, 0)
    b.box(mat(neon, glow=9), x + 0.1, x + 0.9, front - 0.05, front + 0.0, 1.2, 1.25, 0)
    b.box(mat("#7a8098", 0.6), x + 0.05, x + 0.95, front - 0.16, front + 0.04, 0, 0.05, 0.015)
    light("AREA", (x + 0.5, front - 0.3, 1.15), neon, 12, (0.8, 0.2), (math.radians(20), 0, 0))


def hanging_sign(t, x, front, r):
    b = t.b
    word, color = r.choice(SIGNS), r.choice(NEON)
    size, z = 0.44, TALL * 1.02
    width = len(word) * size * 0.62 + 0.3
    # Devant les climatiseurs des fenêtres, pour rester lisible.
    b.box(mat("#171a26", 0.4, 0.4), x - width / 2, x + width / 2, front - 0.36, front - 0.06, z - 0.02, z + 0.56, 0.03)
    text(word, mat(color, glow=6), size, (x, front - 0.375, z + 0.27))
    for zz in (z + 0.02, z + 0.5):
        b.box(mat(color, glow=8), x - width / 2 + 0.05, x + width / 2 - 0.05, front - 0.375, front - 0.36, zz, zz + 0.022, 0)
    light("AREA", (x, front - 0.6, z + 0.2), color, 45, (width, 0.5), (math.radians(35), 0, 0))


def rooftop(t, x0, x1, front, back, z, r):
    """Toit-terrasse : climatisation, verrière, citerne, panneaux solaires ou jardin."""
    b, deep = t.b, back - front
    lines = max(round(deep / 1.5), 1)
    for i in range((x1 - x0) // 2):
        for j in range(lines):
            x, y = x0 + 1 + 2 * i + r.uniform(-0.2, 0.2) + (x1 - x0) % 2 * 0.5, front + deep * (j + 0.5) / lines
            kind = r.random()
            if kind < 0.24:
                b.box(mat("#aab0c2", 0.45, 0.2), x - 0.42, x + 0.42, y - 0.35, y + 0.35, z - 0.1, z + 0.34, 0.04)
                for dx in (-0.2, 0.2):
                    b.cylinder(mat("#2a2f3e", 0.5), x + dx, y, z + 0.3, z + 0.36, 0.15, sides=16)
                    b.box(mat("#7f879c", 0.4, 0.5), x + dx - 0.14, x + dx + 0.14, y - 0.02, y + 0.02, z + 0.355, z + 0.37, 0)
            elif kind < 0.4:
                b.box(mat("#4a5268", 0.5, 0.3), x - 0.6, x + 0.6, y - 0.34, y + 0.34, z - 0.1, z + 0.12, 0.03)
                b.box(mat("#ffcf8a", glow=1.5), x - 0.52, x + 0.52, y - 0.26, y + 0.26, z + 0.12, z + 0.14, 0)
                for dx in (-0.17, 0.17):
                    b.box(mat("#4a5268", 0.5, 0.3), x + dx - 0.015, x + dx + 0.015, y - 0.28, y + 0.28, z + 0.13, z + 0.16, 0)
            elif kind < 0.5:
                b.cylinder(mat("#9a6a58", 0.6), x, y, z + 0.12, z + 0.72, 0.34, sides=20)
                b.cylinder(mat("#b88570", 0.6), x, y, z + 0.72, z + 0.9, 0.36, 0.05, sides=20)
                for dx, dy in ((-0.2, -0.2), (0.2, -0.2), (-0.2, 0.2), (0.2, 0.2)):
                    b.box(mat("#565d72", 0.5, 0.4), x + dx - 0.025, x + dx + 0.025, y + dy - 0.025, y + dy + 0.025, z - 0.1, z + 0.14, 0)
            elif kind < 0.68:  # panneaux solaires, inutiles depuis neuf ans
                with b.within(move(x, y, z + 0.16), turn("X", 24)):
                    b.box(mat("#9aa1b5", 0.4, 0.4), -0.66, 0.66, -0.36, 0.36, -0.03, 0.0, 0.01)
                    for q in range(4):
                        b.box(mat("#1f3566", 0.15, 0.4), -0.62 + q * 0.315, -0.335 + q * 0.315, -0.32, 0.32, 0.0, 0.012, 0)
            elif kind < 0.86:  # jardin
                b.box(mat("#8a6a50", 0.8), x - 0.6, x + 0.6, y - 0.36, y + 0.36, z - 0.1, z + 0.14, 0.03)
                for _ in range(26):
                    b.sphere(mat(r.choice(["#3f8f5a", "#2f7a4c", "#56a868", "#ff8ad0", "#ffc457"]), 0.8), x + r.uniform(-0.52, 0.52), y + r.uniform(-0.28, 0.28), z + r.uniform(0.14, 0.26), r.choice([0.06, 0.08, 0.1]), 5, 7)
    if x1 - x0 >= 6 and deep > 2.4 and r.random() < 0.6:  # panneau publicitaire
        x, y = (x0 + x1) / 2, back - 0.35
        b.box(mat("#171a26", 0.5, 0.3), x - 1.5, x + 1.5, y, y + 0.1, z + 0.25, z + 1.35, 0.03)
        b.box(mat(r.choice(["#b8641c", "#b0246a", "#17659c"]), glow=0.5), x - 1.42, x + 1.42, y - 0.02, y, z + 0.33, z + 1.27, 0.01)
        text(r.choice(["HELIA", "AUBE+", "SOURIEZ", "DORMEZ"]), mat("#fff6e4", glow=3), 0.62, (x, y - 0.04, z + 0.8))
        for dx in (-1.2, 1.2):
            b.box(mat("#565d72", 0.5, 0.4), x + dx - 0.03, x + dx + 0.03, y, y + 0.06, z - 0.1, z + 0.3, 0)
    ax, ay = r.uniform(x0 + 0.4, x1 - 0.4), back - 0.3
    b.tube(mat("#aab0c2", 0.4, 0.6), [(ax, ay, z), (ax, ay, z + 0.95)], 0.016)
    b.sphere(mat("#ff4a4a", glow=14), ax, ay, z + 0.97, 0.03)


def street_detail(t, x, y):
    """Détails au ras du sol : on marche dessus."""
    b, r = t.b, rng(t.id, "deco", x, y)
    kind, gy = r.random(), ground(y + 0.5)
    if kind < 0.35:
        b.cylinder(mat("#7a8096", 0.5, 0.5), x + 0.5, gy, 0, 0.012, 0.32, sides=28)
        for k in range(5):
            b.box(mat("#2a2e3c", 0.6), x + 0.3, x + 0.7, gy - 0.2 + k * 0.09, gy - 0.17 + k * 0.09, 0.01, 0.016, 0)
    elif kind < 0.6:
        b.box(mat("#3a3f50", 0.5, 0.5), x + 0.1, x + 0.9, gy - 0.16, gy + 0.16, 0, 0.012, 0)
        for k in range(9):
            b.box(mat("#8f95aa", 0.4, 0.5), x + 0.14 + k * 0.083, x + 0.17 + k * 0.083, gy - 0.14, gy + 0.14, 0.01, 0.02, 0)
    else:
        for k in range(r.randint(3, 6)):
            with b.within(move(x + r.uniform(0.15, 0.85), gy + r.uniform(-0.45, 0.45), 0.006 + k * 0.007), turn("Z", r.uniform(0, 180))):
                b.box(mat(r.choice(["#e9dfd0", "#ff9ccf", "#9fd8f0", "#ffd77a"]), 0.8), -0.07, 0.07, -0.05, 0.05, 0, 0.006, 0)


# --- Le quai ---------------------------------------------------------------------------

def quai(t):
    b = t.b
    lay(t, tiles(t, "beton", "#8d8980", "#3a3a3c", (2, 2), 0.09, 0.5, 0.9, dirt=0.35), "grass", "flower", *SOLID)
    lay(t, tiles(t, "route", "#585d6b", "#585d6b", (4, 4), 0.02, 0.5, 0.6, dirt=0.3), "path", z=0.01)
    lay(t, tiles(t, "planches", "#a07a58", "#3a2a20", (3, 0.25), 0.2, 0.55, 0.3, True, 0.016, dirt=0.3), "sand", z=0.04)
    border(t, "path", mat("#e9e4d6", 0.6), 0.1, 0.06, 0.0, 0.016)
    paint = mat("#ffc457", 0.6, glow=0.6)
    for x, y in t.cells("path"):  # pointillés au milieu de la route
        road = [[t.tile(x + i, y + j) == "path" for i in (-1, 0, 1, 2)] for j in (-1, 0, 1, 2)]
        if road[1][2] and not road[1][0] and not road[1][3] and y % 2:
            b.box(paint, x + 0.96, x + 1.04, ground(y + 0.8), ground(y + 0.1), 0.0, 0.016, 0)
        elif road[2][1] and not road[0][1] and not road[3][1] and x % 2:
            b.box(paint, x + 0.1, x + 0.8, ground(y + 1.04), ground(y + 0.96), 0.0, 0.016, 0)
    basin(t, sea("mer", "#1c4f60", 0.06, 1.1, 0.7), mat("#6a6f7c", 0.85), mat("#8b8f9c", 0.7))
    border(t, "water", paint, -0.24, 0.1, 0.04, 0.062, ((0.05, 0.3), (0.55, 0.8)), ("sand",))
    for x, y in t.cells("water"):  # pneus contre le quai
        if t.tile(x, y - 1) != "water" and x % 3 == 1:
            with b.within(move(x + 0.5, ground(y), -0.5), turn("X", 90)):
                b.cylinder(mat("#17191f", 0.9), 0, 0, 0, 0.16, 0.27, 0.24, sides=22)
                b.cylinder(mat("#4a4e5a", 0.9), 0, 0, 0.16, 0.165, 0.13, sides=18)
    spots(t, "#ffb257", 75, 6)
    for x0, x1, top, mid, base in t.buildings():
        (containers if base - mid == 1 else warehouse)(t, x0, x1, top, mid, base)
    shadow_weeds(t)
    for x, y in t.cells("flower"):
        gy = ground(y + 0.5)
        if rng(t.id, "corde", x, y).random() < 0.5:
            street_detail(t, x, y)
        else:  # cordage lové
            for k in range(3):
                pts = [(x + 0.5 + math.cos(math.tau * q / 20) * (0.3 - k * 0.07), gy + math.sin(math.tau * q / 20) * (0.3 - k * 0.07), 0.03) for q in range(21)]
                b.limb(mat("#cdb88c", 0.9), pts, [0.035] * 21, 6, 1)


def containers(t, x0, x1, top, mid, base):
    r, x = rng(t.id, "conteneurs", x0, top), x0
    while x < x1:
        w = x1 - x if x1 - x < 6 else r.choice([3, 4])
        with t.b.within(move(x + w / 2, ground(base), 0)):
            conteneur(t.b, r.randint(0, 4), w, TALL)
            if r.random() < 0.3:
                helia(t.b, 0.3 - w / 2 + 0.4, 0.1, TALL * 0.5, 0.3, 1.2)
        x += w


def warehouse(t, x0, x1, top, mid, base):
    """Entrepôt de briques : grandes portes, lanternes orange, toit en dents de scie."""
    b, r = t.b, rng(t.id, x0, top)
    height = max(base - mid, 2) * TALL
    front, back = ground(base), ground(top, height)
    b.box(mat("#8a5648", 0.85), x0, x1, front + 0.1, back, -0.2, height - 0.1, 0.02)
    b.box(mat("#4a505f", 0.7), x0, x1, front + 0.1, back, height - 0.1, height - 0.05, 0)
    band = mat("#c9b8a0", 0.7)
    for z0, z1 in ((0, 0.14), (TALL - 0.05, TALL + 0.05), (height - 0.16, height + 0.08)):
        b.box(band, x0, x1, front + 0.02, front + 0.16, z0, z1, 0.015)
    for x in range(x0, x1):
        spot = (x - x0) % 4
        if spot == 0:
            b.box(band, x - 0.07, x + 0.07, front + 0.04, front + 0.14, 0, height, 0.015)
        b.box(mat("#1d2230", 0.3, 0.3), x + 0.22, x + 0.78, front + 0.06, front + 0.13, TALL + 0.3, TALL + 1.0, 0.02)
        lit = r.random() < 0.3
        b.box(mat("#ffc27a" if lit else "#2a3b50", 0.1, glow=2.2 if lit else 0), x + 0.27, x + 0.73, front + 0.05, front + 0.08, TALL + 0.35, TALL + 0.95, 0)
        for q in (0.42, 0.58):
            b.box(mat("#1d2230", 0.3, 0.3), x + q - 0.012, x + q + 0.012, front + 0.03, front + 0.06, TALL + 0.35, TALL + 0.95, 0)
        if t.tile(x, base - 1) == "door":
            door(t, x, front, "#ffb13b")
        elif spot in (1, 2):
            for k in range(6):
                b.box(mat("#3f7a8a", 0.5, 0.3), x + 0.02 + k * 0.163, x + 0.17 + k * 0.163, front + 0.05, front + 0.12, 0.05, 1.18, 0.02)
            b.box(mat("#ffc457", 0.5), x, x + 1, front + 0.03, front + 0.07, 0.05, 0.16, 0)
        elif spot == 3:
            b.limb(mat("#262a37", 0.5, 0.4), [(x + 0.5, front + 0.1, 1.15), (x + 0.5, front - 0.2, 1.25), (x + 0.5, front - 0.26, 1.15)], [0.02, 0.02, 0.02], 8, 4)
            b.sphere(mat("#ffb45e", glow=12), x + 0.5, front - 0.26, 1.08, 0.07, 8, 12)
            light("AREA", (x + 0.5, front - 0.34, 1.05), "#ffab52", 26, 0.6, (math.radians(20), 0, 0))
    steps = max(round((back - front) / 2.4), 1)
    deep = (back - front - 0.3) / steps
    for k in range(steps):  # verrières en dents de scie
        for x in range(x0, x1, 3):
            y0, xa, xb = front + 0.25 + k * deep, x + 0.1, min(x + 2.9, x1 - 0.1)
            b._push(mat("#6a7284", 0.6, 0.2), [(xa, y0, height), (xb, y0, height), (xb, y0 + deep, height + 0.55), (xa, y0 + deep, height + 0.55)], [(0, 1, 2, 3)])
            b._push(mat("#4f7488", 0.1) if r.random() > 0.14 else mat("#ffc27a", 0.1, glow=1.1), [(u, y0 + deep * v, height + 0.55 * v + 0.01) for u, v in ((xa + 0.3, 0.2), (xb - 0.3, 0.2), (xb - 0.3, 0.6), (xa + 0.3, 0.6))], [(0, 1, 2, 3)])


# --- Le métro --------------------------------------------------------------------------

def metro(t):
    b = t.b
    lay(t, tiles(t, "granito", "#9a8d78", "#4f4638", (1, 1), 0.1, 0.45, 0.3, dirt=0.4), "grass", "flower")
    lay(t, tiles(t, "quai carrelé", "#c2b697", "#6d6450", (0.5, 0.5), 0.08, 0.35, 0.2, second="#a89a7c", mixed=True, dirt=0.3), "sand", z=0.02)
    lay(t, tiles(t, "ligne", "#d8cba6", "#6d6450", (1, 1), 0.05, 0.3, dirt=0.15), "path", z=0.03)
    border(t, "path", mat("#35b88a", 0.4, glow=1.4), 0.12, 0.09, 0.02, 0.036)
    border(t, "path", mat("#e8f0e0", 0.4, glow=0.7), 0.23, 0.03, 0.02, 0.036)
    n = Nodes("ballast")
    stones = n("TexVoronoi", Vector=n.position(), Scale=9.0)
    shade = n.mix(n("SeparateColor", Color=stones.outputs["Color"]).outputs[0], "#3b3634", "#6f665c")
    basin(t, n.done(Base_Color=shade, Roughness=0.9, Normal=n("Bump", Strength=0.9, Distance=0.08, Height=stones.outputs["Distance"])), mat("#4a4540", 0.9), mat("#d9d0b8", 0.6), 0.75)
    border(t, "water", mat("#ffcf3a", 0.5, glow=0.7), -0.3, 0.13, 0.02, 0.045, ((0.03, 0.22), (0.28, 0.47), (0.53, 0.72), (0.78, 0.97)), ("sand", "grass", "flower"))
    for x, y in t.cells("water"):
        if t.tile(x, y - 1) == "water" and t.tile(x, y + 1) != "water":  # une voie au fond de la fosse
            mid = ground(y - 0.35, -0.75)
            for k in range(3):
                b.box(mat("#6a5240", 0.9), x + 0.08 + k * 0.33, x + 0.24 + k * 0.33, mid - 0.85, mid + 0.85, -0.76, -0.68, 0.01)
            for dy in (-0.55, 0.55):
                b.box(mat("#c9ccd6", 0.25, 0.9), x, x + 1, mid + dy - 0.035, mid + dy + 0.035, -0.68, -0.58, 0.01)
    for x, y in t.cells("path"):  # passerelle au-dessus des voies
        for dx in (-1, 1):
            if t.tile(x + dx, y) == "water":
                e = x + 0.5 + dx * 0.47
                b.box(mat("#35b88a", 0.4, 0.4), e - 0.03, e + 0.03, ground(y + 1), ground(y), 0.5, 0.56, 0.01)
                b.box(mat("#35b88a", 0.4, 0.4), e - 0.03, e + 0.03, ground(y + 0.55), ground(y + 0.45), 0, 0.5, 0.01)
    interior(t, mat("#26232a", 0.9), mat("#6a6052", 0.7), mat("#fff3cf", glow=5), metro_wall)
    shadow_weeds(t)
    for x, y in t.cells("flower"):
        street_detail(t, x, y)
    for x in range(1, t.width, 4):
        for y in range(1, t.height, 3):
            if t.tile(x, y) not in SOLID + ("water",):
                home = t.zone(x, y) in ("hall", "quai_nord", "luz")
                lamp(x + 0.5, y + 0.5, "#ffd9a0" if home else "#dff2d8", 95 if home else 60)


def metro_wall(t, x0, x1, front, r):
    """Faïence biseautée, affiches, plaque de station et appliques."""
    b = t.b
    brass = mat("#c9962f", 0.4, 0.4)
    b.box(mat("#a89c80", 0.5), x0, x1, front - 0.02, front + 0.1, 0, WALL - 0.1, 0)
    for k in range(int(WALL / 0.235)):
        z, x = 0.06 + k * 0.235, x0 - (k % 2) * 0.25
        while x < x1:
            b.box(mat(r.choice(["#f2ead4", "#ece2c8", "#e4d9bd", "#f2ead4"]), 0.16, coat=0.5), max(x, x0) + 0.008, min(x + 0.5, x1) - 0.008, front - 0.05, front, z, z + 0.222, 0.028)
            x += 0.5
    for z0, z1 in ((0, 0.12), (WALL - 0.3, WALL - 0.14)):
        b.box(mat("#2f6a5a", 0.35), x0, x1, front - 0.07, front + 0.05, z0, z1, 0.015)
    x = x0 + 1
    while x + 2 <= x1:
        kind = r.random()
        if kind < 0.5:  # affiche encadrée
            b.box(brass, x, x + 1.8, front - 0.1, front - 0.04, 0.62, 2.2, 0.03)
            color = r.choice(["#ffb43a", "#e8557f", "#3f8fb8", "#4fa878", "#7a5fc0"])
            b.box(mat(color, 0.5, glow=0.45), x + 0.09, x + 1.71, front - 0.115, front - 0.095, 0.71, 2.11, 0)
            if color == "#ffb43a":
                helia(b, x + 0.9, front - 0.12, 1.55, 0.36, 2.5)
                text("HELIA", mat("#fff6e4", glow=2), 0.32, (x + 0.9, front - 0.125, 0.96))
            else:
                b.sphere(mat("#fff0d8", 0.6), x + r.uniform(0.5, 1.3), front - 0.11, 1.65, 1, 10, 18, (0.28, 0.01, 0.28))
                for q in range(3):
                    b.box(mat("#fff0d8", 0.6), x + 0.25, x + r.uniform(0.9, 1.55), front - 0.122, front - 0.115, 0.86 + q * 0.13, 0.92 + q * 0.13, 0)
            x += 3
        elif kind < 0.72 and x + 3 <= x1:
            b.box(mat("#1f4f9a", 0.25, coat=0.6), x, x + 2.8, front - 0.1, front - 0.04, 1.3, 1.95, 0.03)
            text("BRUMAIRE", mat("#ffffff", 0.4, glow=1.2), 0.46, (x + 1.4, front - 0.12, 1.62))
            x += 4
        else:
            b.box(brass, x + 0.3, x + 0.7, front - 0.16, front - 0.05, 1.7, 1.78, 0.01)
            b.sphere(mat("#fff0c8", glow=8), x + 0.5, front - 0.16, 1.92, 0.13, 10, 16)
            light("AREA", (x + 0.5, front - 0.4, 1.9), "#ffdca0", 34, 0.5, (math.radians(25), 0, 0))
            x += 2


# --- L'hôpital ---------------------------------------------------------------------------

def hopital(t):
    b = t.b
    lay(t, tiles(t, "lino", "#aebcb8", "#8b9c98", (1, 1), 0.04, 0.3, 0.15, second="#9fb0ac", dirt=0.22, gap=0.012), "grass", "flower")
    lay(t, tiles(t, "salle blanche", "#b4c6c4", "#7d9693", (1, 1), 0.04, 0.16, second="#98aeac", dirt=0.1, gap=0.014), "sand", z=0.01)
    lay(t, tiles(t, "couloir", "#d9e4e0", "#a9bcb8", (1, 1), 0.03, 0.2, dirt=0.12, gap=0.012), "path", z=0.01)
    border(t, "path", mat("#1fa396", 0.4, glow=1.0), 0.12, 0.1, 0.005, 0.018)
    border(t, "path", mat("#ffb43a", 0.4, glow=1.2), 0.24, 0.05, 0.005, 0.018)
    basin(t, sea("fuite", "#1d4a4e", 0.04, 2.2, 0.25), mat("#8fa4a0", 0.6), mat("#9db4b0", 0.5), 0.1)
    interior(t, mat("#1f2a30", 0.9), mat("#8aa5a2", 0.6), mat("#8ffae0", glow=5), hospital_wall)
    shadow_weeds(t)
    for x, y in t.cells("flower"):  # papiers oubliés
        r, gy = rng(t.id, "deco", x, y), ground(y + 0.5)
        for k in range(r.randint(2, 5)):
            with b.within(move(x + r.uniform(0.15, 0.85), gy + r.uniform(-0.45, 0.45), 0.012 + k * 0.007), turn("Z", r.uniform(0, 180))):
                b.box(mat(r.choice(["#ffffff", "#f4efdc", "#bfe8e0", "#ffd0c0"]), 0.8), -0.13, 0.13, -0.09, 0.09, 0, 0.006, 0)
    moods = {"adieux": ("#ffd9a0", 15), "hall": ("#e6fff8", 32), "service": ("#fff0d8", 40), "chambres": ("#cfe8ff", 36), "lingerie": ("#bfe0ff", 36)}
    for x in range(1, t.width, 4):
        for y in range(1, t.height, 3):
            if t.tile(x, y) not in SOLID:
                color, power = moods.get(t.zone(x, y), ("#dcfff6", 85))
                lamp(x + 0.5, y + 0.5, color, power * (0.6 if (x, y) in t.tall else 1))
    sun_inlay(b, 23, 8.5, 3.2, 0.014)  # la salle des adieux, sous l'Anesthésiste
    lamp(23, 8.5, "#ffd9a0", 75, 2.0)


def hospital_wall(t, x0, x1, front, r):
    b = t.b
    white, teal, steel = mat("#f4faf8", 0.4), mat("#2f9c95", 0.4), mat("#c9d4d2", 0.3, 0.6)
    b.box(mat("#e3ebe8", 0.45), x0, x1, front - 0.02, front + 0.1, 0, WALL - 0.05, 0)
    b.box(teal, x0, x1, front - 0.035, front, 0.0, 0.85, 0)
    b.box(white, x0, x1, front - 0.05, front, 0.85, 0.92, 0.01)
    b.box(steel, x0, x1, front - 0.14, front - 0.08, 0.98, 1.05, 0.02)
    b.tube(mat("#ffbe55", 0.2, glow=2.6), [(x0, front - 0.1, WALL - 0.42), (x1, front - 0.1, WALL - 0.42)], 0.045, 10)  # la lumière prise aux dormeurs
    for x in range(x0, x1):
        b.box(steel, x + 0.46, x + 0.54, front - 0.16, front - 0.02, WALL - 0.5, WALL - 0.34, 0.01)
    x = x0 + 1
    while x + 2 <= x1:
        kind = r.random()
        if kind < 0.35:  # fenêtre sur la nuit
            frame(b, white, x, x + 1.8, front - 0.07, front, 1.15, 2.25, 0.07)
            b.box(mat("#22406a", 0.08, glow=0.5), x + 0.06, x + 1.74, front - 0.03, front - 0.02, 1.2, 2.2, 0)
            b.box(white, x + 0.87, x + 0.93, front - 0.06, front - 0.02, 1.2, 2.2, 0)
            for q in range(7):
                h = r.uniform(0.15, 0.5)
                b.box(mat("#12233c", 0.6), x + 0.08 + q * 0.235, x + 0.28 + q * 0.235, front - 0.04, front - 0.03, 1.2, 1.2 + h, 0)
                b.box(mat("#ffc98a", glow=3), x + 0.14 + q * 0.235, x + 0.18 + q * 0.235, front - 0.045, front - 0.04, 1.2 + h * 0.5, 1.24 + h * 0.5, 0)
            x += 3
        elif kind < 0.65:  # porte de chambre
            frame(b, mat("#7f9a98", 0.5), x + 0.2, x + 1.4, front - 0.08, front, 0, 1.95, 0.08)
            b.box(white, x + 0.28, x + 1.32, front - 0.055, front - 0.03, 0, 1.87, 0)
            b.box(mat("#9fe8dc", 0.1, glow=1.6), x + 0.62, x + 0.98, front - 0.06, front - 0.045, 1.05, 1.6, 0.01)
            b.box(steel, x + 1.14, x + 1.22, front - 0.11, front - 0.05, 0.85, 1.0, 0.01)
            b.box(teal, x + 0.5, x + 1.1, front - 0.05, front - 0.02, 2.05, 2.28, 0.02)
            text(str(r.randint(101, 129)), mat("#ffffff", glow=2), 0.2, (x + 0.8, front - 0.055, 2.16), depth=0.006)
            x += 2
        elif kind < 0.82:  # croix de secours
            b.box(white, x + 0.2, x + 1.0, front - 0.06, front - 0.02, 1.25, 1.95, 0.02)
            for w, h in ((0.07, 0.22), (0.22, 0.07)):
                b.box(mat("#ff5a6e", 0.5, glow=1.5), x + 0.6 - w, x + 0.6 + w, front - 0.07, front - 0.06, 1.6 - h, 1.6 + h, 0)
            x += 2
        else:
            b.box(mat("#eafffa", glow=7), x + 0.1, x + 1.5, front - 0.12, front - 0.03, 1.75, 1.85, 0.01)
            light("AREA", (x + 0.8, front - 0.35, 1.75), "#dffff6", 30, (1.4, 0.3), (math.radians(20), 0, 0))
            x += 2


# --- La Nef --------------------------------------------------------------------------------

def nef(t):
    b = t.b
    lay(t, tiles(t, "dallage", "#57507a", "#241f3a", (1, 1), 0.1, 0.25, dirt=0.25, second="#4a4470"), "grass", "flower")
    lay(t, tiles(t, "marbre violet", "#6a6096", "#c9a24f", (2, 2), 0.05, 0.14, second="#3f3866", vein="#c9bdf0", dirt=0.08, gap=0.016, bump=0.08), "sand", z=0.01)
    lay(t, tiles(t, "tapis", "#8f2f55", "#8f2f55", (4, 4), 0.02, 0.9, dirt=0.12), "path", z=0.03)
    gold = mat("#e0a840", 0.3, 0.8, glow=0.5)
    border(t, "path", gold, 0.09, 0.08, 0.02, 0.04)
    border(t, "path", gold, 0.2, 0.025, 0.02, 0.04)
    basin(t, sea("bassin", "#141040", 0.03, 1.4, 0.15), mat("#3a3460", 0.6), gold, 0.25)
    for x, y in t.cells("water"):  # circuits lumineux au fond des bassins
        r = rng(t.id, "circuit", x, y)
        for q in range(3):
            line, px = ground(y + 0.3 + q * 0.33, -0.25), x + r.random()
            b.box(mat("#4fd8ff", glow=3), x, x + 1, line - 0.012, line + 0.012, -0.249, -0.245, 0)
            b.cylinder(mat("#bff2ff", glow=6), px, line, -0.249, -0.243, 0.05, sides=12)
    interior(t, mat("#191529", 0.9), mat("#7a6fac", 0.5), mat("#8a5cff", glow=6), nave_wall)
    shadow_weeds(t)
    for x, y in t.cells("flower"):  # bougies posées au sol
        r = rng(t.id, "deco", x, y)
        for _ in range(3):
            px, py, h = x + r.uniform(0.25, 0.75), ground(y + r.uniform(0.25, 0.75)), r.uniform(0.06, 0.2)
            b.cylinder(mat("#f6e9cf", 0.5, glow=0.3), px, py, 0, h, 0.045, sides=12)
            b.sphere(mat("#ffb84a", glow=9), px, py, h + 0.05, 1, 8, 8, (0.02, 0.02, 0.045))
        light("POINT", (x + 0.5, ground(y + 0.5), 0.5), "#ffb45e", 9, 0.2)
    for x in range(1, t.width, 4):
        for y in range(1, t.height, 4):
            if t.tile(x, y) not in SOLID:
                lamp(x + 0.5, y + 0.5, "#c9b4ff" if (x + y) % 8 else "#ffcf94", 75)


def nave_wall(t, x0, x1, front, r):
    """Ogives et vitraux, piliers sertis de diodes."""
    b = t.b
    rib, peak = mat("#8a80b8", 0.55), WALL - 0.55
    b.box(mat("#5f568c", 0.7), x0, x1, front - 0.02, front + 0.1, 0, WALL - 0.05, 0)
    b.box(rib, x0, x1, front - 0.08, front, 0, 0.16, 0.02)
    b.box(mat("#e0a840", 0.3, 0.8), x0, x1, front - 0.05, front, 0.3, 0.34, 0)
    count = max((x1 - x0) // 2, 1)
    w = (x1 - x0) / count
    for q in range(count + 1):
        x = min(max(x0 + q * w, x0 + 0.12), x1 - 0.12)
        b.box(rib, x - 0.12, x + 0.12, front - 0.16, front, 0, WALL - 0.05, 0.03)
        for k in range(8):
            b.box(mat(r.choice(["#2fe6ff", "#8a5cff", "#ffc457"]), glow=6), x - 0.05, x + 0.05, front - 0.17, front - 0.16, 0.45 + k * 0.2, 0.48 + k * 0.2, 0)
    if x1 - x0 < 2:
        return
    for q in range(count):
        cx, half, foot, spring = x0 + (q + 0.5) * w, min(w * 0.3, 0.62), 0.55, 1.5

        def arch(u):  # hauteur de l'ogive à la distance u de son axe
            return spring + (peak - spring) * (1 - min(abs(u) / half, 1) ** 1.6)
        outline = [(-half - 0.07, foot - 0.07), (half + 0.07, foot - 0.07)] + [(half * 1.1 * (1 - k / 8), arch(half * (1 - k / 8)) + 0.07) for k in range(17)]
        b._push(mat("#14102a", 0.5), [(cx + px, front - 0.035, pz) for px, pz in outline], [tuple(range(len(outline)))])
        colors = r.choice([("#ffb43a", "#ff5a7a", "#ffe29a"), ("#2fb8ff", "#8a5cff", "#9ff0ff"), ("#ff5fb0", "#ffb43a", "#8a5cff")])
        for i in range(6):  # éclats de verre autour d'un soleil
            xa, xb = -half + half * i / 3, -half + half * (i + 1) / 3
            for j in range(5):
                za, zb = foot + (peak - foot) * j / 5, foot + (peak - foot) * (j + 1) / 5
                tops = [max(za, min(zb, arch(u)) - 0.02) for u in (xb - 0.012, xa + 0.012)]
                if max(tops) > za + 0.03:
                    b.quad(mat(colors[(i * 2 + j + q) % 3], 0.2, glow=1.7), (cx + xa + 0.012, front - 0.045, za), (cx + xb - 0.012, front - 0.045, za), (cx + xb - 0.012, front - 0.045, tops[0]), (cx + xa + 0.012, front - 0.045, tops[1]))
        b.sphere(mat("#fff0c0", glow=4), cx, front - 0.05, spring + 0.1, 1, 10, 20, (0.17, 0.012, 0.17))
        light("AREA", (cx, front - 0.5, 1.5), colors[0], 20, (1.0, 1.4), (math.radians(50), 0, 0))


# --- La Tour ---------------------------------------------------------------------------------

def tour(t):
    b = t.b
    lay(t, tiles(t, "marbre blanc", "#d9d2c6", "#c99a45", (1, 1), 0.04, 0.12, vein="#9a8f86", dirt=0.05, gap=0.012, bump=0.05), "grass", "flower")
    lay(t, tiles(t, "marbre clair", "#efe8dc", "#c99a45", (1, 1), 0.03, 0.1, second="#bfb2a4", vein="#b8a890", dirt=0.04, gap=0.018, bump=0.05), "sand", z=0.015)
    lay(t, tiles(t, "tapis d'honneur", "#2c3a66", "#2c3a66", (4, 4), 0.02, 0.9, dirt=0.06), "path", z=0.03)
    gold = mat("#e8b04a", 0.25, 0.9, glow=0.35)
    border(t, "path", gold, 0.08, 0.1, 0.02, 0.045)
    border(t, "path", gold, 0.22, 0.025, 0.02, 0.04)
    border(t, "sand", gold, 0.06, 0.05, 0.01, 0.025)
    basin(t, sea("bassin doré", "#a8741f", 0.03, 1.6, 0.9), mat("#e9e2d4", 0.4), gold, 0.3)
    interior(t, mat("#241f2a", 0.8), mat("#e0a840", 0.3, 0.8), mat("#ffd98a", glow=6), tower_wall)
    shadow_weeds(t)
    for x, y in t.cells("flower"):
        sun_inlay(b, x + 0.5, y + 0.5, 0.36, 0.006)
    for x in range(1, t.width, 4):
        for y in range(1, t.height, 4):
            if t.tile(x, y) not in SOLID:
                lamp(x + 0.5, y + 0.5, *(("#ffc76a", 62) if y < 11 else ("#fff0d8", 40)))


def tower_wall(t, x0, x1, front, r):
    b = t.b
    gold = mat("#e0a840", 0.28, 0.9)
    b.box(mat("#e6dfd2", 0.35), x0, x1, front - 0.02, front + 0.1, 0, WALL - 0.05, 0)
    for z0, z1 in ((0, 0.14), (WALL - 0.34, WALL - 0.26)):
        b.box(gold, x0, x1, front - 0.06, front, z0, z1, 0.01)
    for x in range(x0, x1 + 1, 2):
        cx = min(max(x, x0 + 0.1), x1 - 0.1)
        for dx in (-0.05, 0, 0.05):
            b.box(gold, cx + dx - 0.015, cx + dx + 0.015, front - 0.07, front, 0.14, WALL - 0.34, 0)
    for x in range(x0, x1 - 1, 2):
        kind = r.random()
        if kind < 0.45:  # baie sur la ville
            b.box(mat("#131c38", 0.05, glow=0.6), x + 0.3, x + 1.7, front - 0.03, front - 0.02, 0.35, 2.25, 0)
            for q in range(9):
                h = r.uniform(0.3, 1.1)
                b.box(mat("#1d2a4e", 0.6), x + 0.32 + q * 0.153, x + 0.45 + q * 0.153, front - 0.035, front - 0.03, 0.35, 0.35 + h, 0)
                for k in range(int(h * 7)):
                    if r.random() < 0.55:
                        b.box(mat(r.choice(["#ffcf8a", "#ffcf8a", "#ff6fc0", "#4fd8ff"]), glow=4), x + 0.36 + q * 0.153, x + 0.39 + q * 0.153, front - 0.04, front - 0.035, 0.42 + k * 0.13, 0.46 + k * 0.13, 0)
            frame(b, gold, x + 0.26, x + 1.74, front - 0.07, front - 0.02, 0.31, 2.29, 0.05)
        elif kind < 0.75:
            b.box(mat("#fff0d0", glow=3.2), x + 0.94, x + 1.06, front - 0.06, front - 0.02, 0.45, 2.15, 0.02)
            light("AREA", (x + 1, front - 0.4, 1.3), "#ffe2ac", 24, (0.3, 1.6), (math.radians(60), 0, 0))
        else:
            helia(b, x + 1, front - 0.05, 1.4, 0.5, 2.2)


# --- L'île --------------------------------------------------------------------------------------

def souvenir(t):
    """Île au soleil : relief et rivage adoucis à partir de la grille."""
    k, rows = 6, t.height + 2 * t.margin
    kinds = np.array([[t.tile(x, y - t.margin) for x in range(t.width)] for y in range(rows)])

    def soft(mask, radius):
        return blur(np.pad(mask.astype(np.float32).repeat(k, 0).repeat(k, 1), 1, "edge"), radius)

    ragged = blur(np.random.default_rng(4).random((rows * k + 2, t.width * k + 2)).astype(np.float32), 4)
    ragged = (ragged - ragged.mean()) / ragged.std()  # rivages et lisières irréguliers
    land = soft(kinds != "water", 7) + ragged * 0.05
    sand, path = soft((kinds == "sand") | (kinds == "water"), 7) + ragged * 0.05, soft(kinds == "path", 5) + ragged * 0.03
    shore = soft(kinds != "water", 11)
    step = np.clip((land - 0.3) / 0.4, 0, 1)
    h, w = land.shape
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    corner = (np.arange(h - 1)[:, None] * w + np.arange(w - 1)[None]).ravel()
    faces = np.stack([corner, corner + w, corner + w + 1, corner + 1], -1).tolist()

    def surface(name, z, colors, material):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(np.stack([(xs - 0.5) / k, -((ys - 0.5) / k - t.margin) * DEPTH, np.broadcast_to(z, xs.shape)], -1).reshape(-1, 3).tolist(), [], faces)
        layer = mesh.attributes.new("teintes", "FLOAT_COLOR", "POINT")
        layer.data.foreach_set("color", np.stack(colors + [np.ones_like(land)], -1).astype(np.float32).ravel())
        mesh.materials.append(material)
        mesh.shade_smooth()
        add(mesh, name)

    n = Nodes("terre")
    tint = n("SeparateColor", Color=n("Attribute", {"attribute_name": "teintes"}).outputs["Color"])
    fine, broad = n("TexNoise", Vector=n.position(), Scale=9.0, Detail=6.0, Roughness=0.65), n("TexNoise", Vector=n.position(), Scale=0.9, Detail=4.0)
    grass = n.ramp(n.math("ADD", n.math("MULTIPLY", fine, 0.45), n.math("MULTIPLY", broad, 0.55)), (0.34, "#3f8a3a"), (0.5, "#64ab48"), (0.66, "#a2cc5c"))
    wavy = n.math("MULTIPLY", n.math("SUBTRACT", fine, 0.5), 0.5)
    on_sand, on_path = (n("MapRange", {"interpolation_type": "SMOOTHSTEP"}, Value=n.math("ADD", tint.outputs[q], wavy), _1=0.4, _2=0.55) for q in (0, 1))
    color = n.mix(on_path, n.mix(on_sand, grass, n.ramp(fine, (0.3, "#dcc08a"), (0.7, "#f6e6bd"))), n.ramp(fine, (0.3, "#c49a68"), (0.7, "#e2c190")))
    surface("terre", -0.55 + 0.55 * step * step * (3 - 2 * step), [sand, path, shore], n.done(Base_Color=color, Roughness=0.9, Normal=n("Bump", Strength=0.35, Distance=0.05, Height=fine)))

    n = Nodes("lagon")
    tint = n("SeparateColor", Color=n("Attribute", {"attribute_name": "teintes"}).outputs["Color"])
    wave = n("TexNoise", Vector=n.position((1, 1.5, 1)), Scale=1.5, Detail=5.0, Distortion=0.8)
    swell = n.math("SUBTRACT", wave, 0.5)
    color = n.ramp(n.math("ADD", tint.outputs[2], n.math("MULTIPLY", swell, 0.14)), (0.0, "#1f6fae"), (0.18, "#2f9ccb"), (0.36, "#58cdd6"), (0.5, "#a8ecdf"))
    foam = n("MapRange", {"interpolation_type": "SMOOTHSTEP"}, Value=n.math("ADD", tint.outputs[0], n.math("MULTIPLY", swell, 0.35)), _1=0.38, _2=0.46)
    surface("lagon", np.float32(-0.2), [land, path, shore], n.done(Base_Color=n.mix(foam, color, "#ffffff"), Roughness=0.08, Normal=n("Bump", Strength=0.25, Distance=0.12, Height=wave)))
    b = t.b
    for x, y in t.cells("grass", "flower"):
        r = rng(t.id, "herbe", x, y)
        for _ in range(34):
            px, py = x + r.random(), y + r.random()
            at = int((py + t.margin) * k) + 1, int(px * k) + 1
            if land[at] > 0.72 and sand[at] < 0.3 and path[at] < 0.3:
                lean, g = r.uniform(-0.07, 0.07), ground(py)
                b._push(mat(r.choice(["#4f9a3f", "#7cbf52", "#a9d468", "#3f8a3a"]), 0.8), [(px - 0.022, g, 0), (px + 0.022, g, 0), (px + lean, g, r.uniform(0.1, 0.24))], [(0, 1, 2)])
    for x, y in t.cells("flower"):
        r = rng(t.id, "fleurs", x, y)
        petals = r.choice(["#ffffff", "#ff8fb8", "#ffd34a", "#b48cff", "#ff7a5a"])
        for _ in range(9):
            px, g, top = x + r.uniform(0.08, 0.92), ground(y + r.uniform(0.08, 0.92)), r.uniform(0.16, 0.3)
            b.tube(mat("#3f8a3a", 0.8), [(px, g, 0), (px, g, top)], 0.01, 5)
            for q in range(5):
                a = math.tau * q / 5
                b.sphere(mat(petals, 0.6), px + math.cos(a) * 0.045, g + math.sin(a) * 0.045, top, 0.034, 5, 7, (1, 1, 0.5))
            b.sphere(mat("#ffc42e", 0.6), px, g, top + 0.015, 0.026, 5, 7)


# lieu : (fonction, ciel, force du ciel, exposition, soleil ou lune (couleur, force, angles))
THEMES = {
    "quai": (quai, "#62708f", 0.7, 0.55, ("#c6d2f2", 1.9, (40, 26))),
    "neons": (neons, "#5d5f9a", 0.7, 0.55, ("#c4c8ff", 1.7, (38, 24))),
    "metro": (metro, "#8f84a0", 0.28, 0.35, None),
    "hopital": (hopital, "#a9d0d0", 0.3, 0.15, None),
    "nef": (nef, "#7a6ac0", 0.5, 0.45, None),
    "tour": (tour, "#e0c9a8", 0.26, 0.1, None),
    "souvenir": (souvenir, "#a9d8ff", 0.85, -0.25, ("#fff0cf", 4.2, (38, 30))),
}


def scene(map_id, samples=24):
    """Construit la carte et sa lumière ; il ne reste qu'à poser une caméra."""
    draw, sky, strength, exposure, sun = THEMES[map_id]
    reset(samples, sky, strength, exposure=exposure, glow=0.8)
    t = Town(map_id)
    draw(t)
    t.b.box(mat("#0a0c12", 0.9), -30, t.width + 30, ground(t.height + 30), ground(-30), -3, -2.6, 0)  # rien n'éclaire par-dessous
    t.b.build()
    for e in t.data["entities"]:  # lampes, feux et enseignes éclairent vraiment le sol
        if "light" in e and "glow" in e and "if" not in e:
            w, (x, y) = e.get("size", [1, 1])[0], e["cell"]
            light("POINT", (x + w / 2, ground(y + 1) - 0.2, 1.7), e["glow"], e["light"] * 1.1, 0.5)
    if sun:
        color, power, (tilt, side) = sun
        light("SUN", (0, 0, 50), color, power, 0.12, (math.radians(tilt), math.radians(side), 0))
    return t


def region(x, y, w, h, px):
    """Caméra du jeu sur une partie de la carte, en cases."""
    camera = top_camera(w, h, px)
    camera.location.x += x
    camera.location.y -= y * DEPTH


CHUNK, LAP, PX = 16, 0.5, 96  # cases par morceau, recouvrement, pixels par case


def bake(map_id):
    """Rend la carte par morceaux qui se recouvrent ; finish.py les assemble. Reprend là où un rendu s'est arrêté."""
    t = scene(map_id, 8)
    bpy.context.scene.cycles.use_light_tree = False  # un quart plus rapide ici, sans différence visible
    rows = t.height + 2 * MARGIN
    for cy in range(math.ceil(rows / CHUNK)):
        for cx in range(math.ceil(t.width / CHUNK)):
            x, y = cx * CHUNK, cy * CHUNK
            path = os.path.join(ROOT, "build/art/maps/%s/%d_%d.png" % (map_id, cx, cy))
            if os.path.exists(path):
                continue
            region(x - LAP, y - MARGIN - LAP, min(CHUNK, t.width - x) + 2 * LAP, min(CHUNK, rows - y) + 2 * LAP, PX)
            render(path)
