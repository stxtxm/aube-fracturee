"""Images pleines, en perspective : décors de combat, scènes de l'histoire et écran titre.

Les scènes sont carrées et l'écran les recadre : couché, il ne montre que le milieu de la
hauteur ; debout, que le milieu de la largeur. L'essentiel tient donc au centre.
Aperçu rapide : SPP=8 ZOOM=25 blender … -- scene:title
"""
import math
import os

import bpy
import maps
from kit import ROOT, Builder, Matrix, Nodes, add, aim, light, mat, move, reset, rgb, rng, save, text, turn
from maps import ground, helia
from people import CAST, cat, person
from props import GOLD, MID, PROPS, m, ring

SPP, ZOOM = int(os.environ.get("SPP", 40)), int(os.environ.get("ZOOM", 100))
SIDE = 1600


def shoot(name, at, pitch, fov, w=SIDE, h=SIDE, transparent=False):
    """Photo prise de `at` vers le nord ; `pitch` baisse le regard, `fov` est l'angle vertical (degrés)."""
    camera = bpy.data.cameras.new("camera")
    camera.sensor_fit, camera.clip_end, camera.angle = "VERTICAL", 4000, math.radians(fov)
    scene = bpy.context.scene
    scene.camera = add(camera, "camera", at, (math.radians(90 - pitch), 0, 0))
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = w, h, ZOOM
    save(name, transparent)


# --- Lointains -----------------------------------------------------------------

def sky(*stops, strength=1.0, stars=0.0):
    """Ciel en dégradé, de l'horizon (0) au zénith (1)."""
    n = Nodes.__new__(Nodes)  # les mêmes outils, sur l'arbre du ciel
    n.tree = bpy.context.scene.world.node_tree
    toward = n("TexCoord").outputs["Generated"]
    up = n("SeparateXYZ", Vector=toward).outputs[2]
    cloud = n("TexNoise", Vector=n("VectorMath", {"operation": "MULTIPLY"}, _0=toward, _1=(1.4, 1.4, 5.0)), Scale=2.2, Detail=6.0, Roughness=0.6, Distortion=0.5)
    color = n.ramp(n.math("ADD", up, n.math("MULTIPLY", n.math("SUBTRACT", cloud, 0.5), 0.22)), *stops)
    if stars:
        dots = n("TexVoronoi", Vector=toward, Scale=110.0)
        spark = n.math("MULTIPLY", n.math("LESS_THAN", dots.outputs["Distance"], 0.045), n.math("GREATER_THAN", up, 0.1))
        color = n.mix(n.math("MULTIPLY", spark, stars), color, "#dfe8ff", "ADD")
    background = n.tree.nodes["Background"]
    n.link(color, background.inputs[0])
    background.inputs[1].default_value = strength


def panes(name, wall, lit, power, size):
    """Mur d'immeuble lointain : une trame de fenêtres, dont la part `lit` est allumée."""
    n = Nodes(name)
    place, normal = (n("SeparateXYZ", Vector=n("NewGeometry").outputs[key]) for key in ("Position", "Normal"))
    across = n.math("DIVIDE", n.math("ADD", place.outputs[0], place.outputs[1]), size[0])
    up = n.math("DIVIDE", place.outputs[2], size[1])

    def near(value, middle, reach):
        return n("Math", {"operation": "COMPARE"}, _0=value, _1=middle, _2=reach)
    glass = n.math("MULTIPLY", near(n.math("FRACT", across), 0.5, 0.3), near(n.math("FRACT", up), 0.5, 0.27))
    glass = n.math("MULTIPLY", glass, near(normal.outputs[2], 0.0, 0.3))
    chance = n("TexWhiteNoise", {"noise_dimensions": "2D"}, Vector=n("CombineXYZ", X=n.math("FLOOR", across), Y=n.math("FLOOR", up)))
    tone = n("ValToRGB", {}, Fac=n("SeparateColor", Color=chance.outputs["Color"]).outputs[1])
    tone.color_ramp.interpolation = "CONSTANT"
    for k, color in enumerate(("#ffb869", "#ffd9a0", "#ff9d5c", "#7fd4ff", "#ff8ac8")):
        stop = tone.color_ramp.elements[k] if k < 2 else tone.color_ramp.elements.new(0.5)
        stop.position = (0.0, 0.34, 0.6, 0.82, 0.93)[k]
        stop.color = (*rgb(color), 1)
    on = n.math("MULTIPLY", glass, n.math("LESS_THAN", chance.outputs["Value"], lit))
    return n.done(Base_Color=n.mix(glass, wall, "#0b1220"), Roughness=0.6, Emission_Color=tone, Emission_Strength=n.math("MULTIPLY", on, power))


def city(b, seed, x0, x1, y, low, high, walls, size, calm=None):
    """Un rang d'immeubles lointains ; `calm` ménage un creux autour de cette abscisse."""
    r, x = rng("ville", seed), x0
    while x < x1:
        w = r.uniform(7, 15) * size
        h = low + (high - low) * r.random() ** 1.8
        if calm is not None:
            h *= 0.35 + 0.65 * min(abs(x + w / 2 - calm) / (30 * size), 1)
        d = r.uniform(8, 14) * size
        b.box(r.choice(walls), x, x + w, y, y + d, -4, h, 0.15 * size)
        roof = r.random()
        if roof < 0.4:
            b.box(r.choice(walls), x + w * 0.25, x + w * 0.7, y + d * 0.2, y + d * 0.8, h, h + r.uniform(2, 6) * size, 0.1 * size)
        elif roof < 0.7:
            b.limb(mat("#2b3247", 0.6), [(x + w / 2, y, h), (x + w / 2, y, h + 7 * size)], [0.25 * size, 0.1 * size], 6, 1)
            b.sphere(mat("#ff4a4a", glow=20), x + w / 2, y, h + 7.2 * size, 0.45 * size, 6, 8)
        if r.random() < 0.3:  # enseigne verticale
            z, tall = h * r.uniform(0.35, 0.6), h * r.uniform(0.18, 0.34)
            at = x + w * r.choice([0.08, 0.84])
            b.box(mat(r.choice(maps.NEON), glow=5), at, at + 0.9 * size, y - 0.5 * size, y - 0.1, z, z + tall, 0)
        x += w + r.uniform(0.2, 2.5) * size


def haze(y, color, strength, top, alpha, bottom=-3.0):
    """Nappe de brume devant un rang d'immeubles : elle détache les distances."""
    n = Nodes("brume %s" % y)
    up = n("SeparateXYZ", Vector=n("NewGeometry").outputs["Position"]).outputs[2]
    fade = n("MapRange", {"interpolation_type": "SMOOTHSTEP"}, Value=up, _1=bottom, _2=top, _3=1.0, _4=0.0)
    material = n.done(Base_Color="#000000", Roughness=1.0, Emission_Color=color, Emission_Strength=strength, Alpha=n.math("MULTIPLY", fade, alpha))
    n.shader.inputs["Specular IOR Level"].default_value = 0.0
    b = Builder()
    b.quad(material, (-1500, y, bottom), (1500, y, bottom), (1500, y, top), (-1500, y, top))
    b.build()


def sun_matter(strength):
    n = Nodes("soleil %s" % strength)
    swirl = n("TexNoise", Vector=n("TexCoord").outputs["Object"], Scale=0.12, Detail=8.0, Roughness=0.62, Distortion=1.4)
    return n.done(Base_Color="#ffb52e", Roughness=0.6, Emission_Color=n.ramp(swirl, (0.28, "#ff7a1c"), (0.5, "#ffae34"), (0.68, "#ffd968"), (0.85, "#fff6d8")), Emission_Strength=strength)


def tower(b, x, y, high, glow=7.0):
    """La Tour Phare d'HELIA : un fût clair aux nervures d'or, et sa couronne qui retient le soleil.
    `glow` : force du soleil captif, 0 quand la couronne est vide."""
    white, gold, line = mat("#8d90a6", 0.5), mat("#c9923a", 0.35, 0.7), mat("#ffc46a", glow=4 if glow else 0.6)
    r = high * 0.095
    shape = [(0.0, 1.5), (0.06, 1.15), (0.3, 0.86), (0.62, 0.66), (0.8, 0.72), (0.86, 0.95), (0.88, 0.95)]
    b.loft(white, [(x, y, high * z, r * k, r * k) for z, k in shape], 40, 4)
    for q in range(10):
        a = math.tau * (q + 0.5) / 10
        c, s = math.cos(a), math.sin(a)
        b.limb(gold if q % 2 else line, [(x + c * r * k * 1.02, y + s * r * k * 1.02, high * z) for z, k in shape], [r * 0.035] * len(shape), 6, 3)
    for z, k in ((0.06, 1.2), (0.3, 0.9), (0.62, 0.7), (0.88, 1.0)):
        ring(b, gold, (x, y, high * z), r * k, r * 0.06, count=48)
    heart = high + r * 0.35
    for q in range(6):  # griffes de la couronne
        a = math.tau * (q + 0.5) / 6
        c, s = math.cos(a), math.sin(a)
        b.limb(gold, [(x + c * r * k, y + s * r * k, high * 0.88 + r * z) for k, z in ((0.9, 0), (1.55, 1.0), (1.5, 2.3), (0.95, 3.2))], [r * 0.09, r * 0.1, r * 0.075, r * 0.02], 8, 6)
    if glow:
        b.sphere(sun_matter(glow), x, y, heart, r * 1.12, 28, 40)
        light("POINT", (x, y - r * 2.2, heart), "#ffb45a", high * high * 60, r)
    return heart


def bay(lit=0.3, sun=7.0, mood="nuit"):
    """La baie de Port-Brumaire vue du quai : la mer, la ville en face et la Tour Phare."""
    b = Builder()
    for k, (wall, part, power, half, y, low, high, size) in enumerate((("#262f52", 0.55, 2.0, 330, 420, 22, 74, 1.3), ("#1b2342", 0.8, 3.2, 260, 340, 12, 52, 1.15), ("#121831", 1.0, 4.2, 230, 268, 5, 24, 1.0))):
        city(b, mood + str(k), -half, half, y, low, high, [panes(mood + str(k), wall, lit * part, power, (1.9, 2.6))], size, 0 if k else None)
    b.box(mat("#1a2033", 0.9), -900, 900, 262, 900, -4, -0.6, 0)
    water = maps.sea("baie", "#0c2434", 0.09, 0.16, 0.9)
    b.quad(water, (-1500, -12, -1.5), (1500, -12, -1.5), (1500, 1500, -1.5), (-1500, 1500, -1.5))
    tower(b, 0, 300, 58, sun)
    b.build()


# --- Premier plan ----------------------------------------------------------------

def pier(b):
    """Le ponton de bois du Quai 9, face à la baie."""
    r = rng("ponton")
    tones = [mat(c, 0.46) for c in ("#5f4a3c", "#6d5545", "#574336", "#665041")]
    for k in range(-10, 46):
        y = 0.75 - k * 0.3
        cut = r.uniform(-4, 4)
        for x0, x1 in ((-14, cut), (cut, 14)):
            b.box(r.choice(tones), x0 - 0.02, x1 + 0.02, y - 0.285, y, -0.12, 0, 0.012)  # les bouts se recouvrent : pas d'arête qui brille
    b.box(mat("#3a2d26", 0.7), -14, 14, 3.66, 3.8, -0.6, 0.06, 0.02)
    for x in (-9.6, -6.4, -3.2, 3.2, 6.4, 9.6):
        b.cylinder(mat("#3a4054", 0.45, 0.5), x, 3.4, 0, 0.34, 0.13, 0.11, 20)
        b.cylinder(mat("#3a4054", 0.45, 0.5), x, 3.4, 0.34, 0.46, 0.17, 0.15, 20)
        b.cylinder(mat("#ffc46a", glow=8), x, 3.4, 0.3, 0.335, 0.135, sides=20)


def put(b, name, x, y, pose=None, **changes):
    """Pose un personnage ; `yaw` 180 le montre de dos. Renvoie le repère de ses mains."""
    with b.within(move(x, y, 0)):
        return person(b, {**CAST[name], **changes}, pose)


def prop(b, name, x, y, k=0, spin=0.0):
    with b.within(move(x, y, 0), turn("Z", spin), move(0, -MID, 0)):
        PROPS[name][0](b, k)


def lueur(b, x, y, z, size=0.085, power=26):
    """Le petit morceau de soleil qui guide Kael."""
    b.sphere(mat("#ffd88a", glow=26), x, y, z, size, 14, 20)
    for q in range(8):
        a = math.tau * q / 8 + 0.2
        c, s = math.cos(a), math.sin(a)
        b.limb(mat("#ffc04a", glow=10), [(x + c * size * 1.5, y, z + s * size * 1.5), (x + c * size * 2.1, y, z + s * size * 2.1)], [size * 0.16, size * 0.05], 6, 1)
    light("POINT", (x, y - 0.1, z), "#ffbf66", power, 0.12)


def backlight(warm="#ffb45a", cool="#6f8ff0", key=3.0, fill=0.9, side="#ff5fbb", rim=1.6):
    """Contre-jour : la ville éclaire les contours, le ciel débouche les ombres."""
    light("SUN", (0, 0, 9), warm, key * 0.4, 0.2, aim((0, 0, 0), (0.0, -0.95, -0.42)))
    light("SUN", (0, 0, 9), warm, key, 0.2, aim((0, 0, 0), (-0.8, -0.55, -0.3)))
    light("SUN", (0, 0, 9), side, rim, 0.2, aim((0, 0, 0), (0.95, -0.35, -0.3)))
    light("SUN", (0, 0, 9), cool, fill, 0.6, aim((0, 0, 0), (-0.35, 0.75, -0.6)))


NIGHT = ((0.0, "#3a2c58"), (0.1, "#232450"), (0.34, "#111634"), (1.0, "#070a1a"))
EYE = (0, -9.05, 1.22)  # les pieds d'un personnage en (0, 0) arrivent aux deux tiers de l'image


def title_sky():
    reset(SPP, exposure=0.5, glow=0.8)
    sky(*NIGHT, strength=0.9, stars=0.7)


def title(_name):
    title_sky()
    bay(0.34)
    haze(255, "#54406e", 0.5, 26, 0.5)
    haze(330, "#6a4a78", 0.6, 46, 0.55)
    haze(410, "#7a5684", 0.7, 70, 0.5)
    shoot("pictures/title", EYE, 0, 45)


def title_hero(_name):
    title_sky()
    bpy.context.scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.55
    b = Builder()
    pier(b)
    backlight()
    put(b, "kael", -0.34, 0.1, {"yaw": 172, "head": (-10, -6, 0), "arms": (4, 14, 10, 30), "legs": (-3, 2, 5, 4)})
    prop(b, "scooter", 1.12, 0.35, spin=14)
    lueur(b, -1.02, 0.0, 1.42)
    b.build()
    shoot("pictures/title_hero", EYE, 0, 45, transparent=True)


# --- Scènes de l'histoire -----------------------------------------------------------

def clock(b, x, y, hour=8):
    """Horloge de quai : il est huit heures, et il fait nuit."""
    dark, face = mat("#1a1e2c", 0.45, 0.3), mat("#ffedc8", glow=0.9)
    b.cylinder(dark, x, y, 0, 0.14, 0.24, 0.16, 24)
    b.limb(dark, [(x, y, 0.1), (x, y, 2.35)], [0.075, 0.055], 14, 1)
    with b.within(move(x, y, 2.9), turn("X", 90)):
        b.cylinder(dark, 0, 0, -0.16, 0.16, 0.62, sides=48)
        b.cylinder(mat("#c9923a", 0.35, 0.8), 0, 0, 0.14, 0.19, 0.64, sides=48)
        b.cylinder(face, 0, 0, 0.16, 0.2, 0.55, sides=48)
    for q in range(12):
        a = math.tau * q / 12
        size = 0.05 if q % 3 == 0 else 0.025
        b.sphere(dark, x + math.sin(a) * 0.46, y - 0.2, 2.9 + math.cos(a) * 0.46, 1, 8, 10, (size, 0.012, size))
    for a, reach, thick in ((math.tau * hour / 12, 0.3, 0.05), (0.0, 0.42, 0.036)):
        b.limb(dark, [(x, y - 0.215, 2.9), (x + math.sin(a) * reach, y - 0.215, 2.9 + math.cos(a) * reach)], [thick, thick * 0.7], 8, 1)
    light("POINT", (x, y - 0.5, 2.9), "#ffe3b0", 90, 0.5)


def intro_1(_name):
    """Huit heures du matin : tout le monde attend le soleil, l'horizon reste noir."""
    reset(SPP, exposure=0.55, glow=0.8)
    sky((0.0, "#5f7396"), (0.05, "#34466e"), (0.2, "#151d3c"), (1.0, "#080b1c"), strength=0.9, stars=0.6)
    b = Builder()
    b.quad(maps.sea("large", "#10304a", 0.1, 0.16, 0.9), (-1500, -12, -1.5), (1500, -12, -1.5), (1500, 1500, -1.5), (-1500, 1500, -1.5))
    city(b, "cap", -260, -95, 300, 6, 26, [panes("cap", "#141b36", 0.16, 2.6, (1.9, 2.6))], 1.0)
    city(b, "cap2", 110, 270, 320, 6, 24, [panes("cap2", "#141b36", 0.16, 2.6, (1.9, 2.6))], 1.0)
    pier(b)
    clock(b, 0.72, 1.0)
    put(b, "passant", -0.55, 0.5, {"yaw": 176, "head": (6, -4, 0), "arms": (8, 24, 40, 86)})
    put(b, "voisine", -1.35, 0.8, {"yaw": 186, "head": (-10, -6, 0)})
    put(b, "gamin", 0.06, 0.25, {"yaw": 184, "head": (4, -14, 0)})
    put(b, "habitant", 1.75, 0.5, {"yaw": 170, "head": (12, -2, 0)})
    backlight("#9fb8ff", "#5f7fd0", 1.6, 0.9, "#8fa8ff", 0.9)
    b.build()
    haze(290, "#4a6088", 0.6, 22, 0.5)
    shoot("pictures/intro_1", EYE, 0, 45)


def intro_2(_name):
    """HELIA vend la lumière ; à deux pas, on vit dans le noir."""
    reset(SPP, sky="#20284a", sky_strength=0.5, exposure=0.5, glow=0.8)
    b, r = Builder(), rng("vitrine")
    for k in range(-9, 9):
        for q in range(-6, 5):
            b.box(mat(r.choice(["#4a4d5e", "#525567", "#444758"]), 0.32), k + 0.01, k + 0.99, q + 0.01, q + 0.99, -0.1, 0, 0.012)
    wall = mat("#3b3f58", 0.85)
    b.box(wall, -9, 9, 2.0, 2.4, 0, 9, 0)
    for x in range(-8, 9, 2):  # fenêtres éteintes
        for z in (3.4, 5.9):
            b.box(mat("#1a1e30", 0.5), x + 0.35, x + 1.65, 1.94, 2.05, z, z + 1.6, 0.02)
            b.box(mat("#131a2c", 0.15, 0.2), x + 0.45, x + 1.55, 1.92, 2.0, z + 0.1, z + 1.5, 0)
    gold = m(GOLD)
    b.box(mat("#efe7d8", 0.45), -3.5, -0.3, 1.1, 2.1, 0, 3.1, 0.05)  # la boutique
    b.box(gold, -3.56, -0.24, 1.04, 2.1, 2.28, 2.4, 0.02)
    b.box(mat("#7a4c22", 0.8, glow=0.35), -3.3, -0.5, 1.07, 1.12, 0.55, 2.2, 0)
    helia(b, -2.9, 1.0, 2.75, 0.27, 2.2)
    text("HELIA", mat("#e8932c", glow=1.6), 0.5, (-1.62, 1.05, 2.74), depth=0.04)
    for x in (-3.0, -2.35, -1.7, -1.05):  # ampoules en vitrine
        for z in (0.72, 1.4):
            b.box(mat("#d9cdb4", 0.5), x - 0.26, x + 0.26, 0.9, 1.1, z - 0.06, z - 0.02, 0.005)
            b.cylinder(gold, x, 1.0, z, z + 0.08, 0.06, sides=16)
            b.sphere(mat("#ffb640", glow=5), x, 1.0, z + 0.22, 0.13, 12, 16)
    with b.within(move(-0.42, 0.3, 0), turn("X", 6)):  # le prix du jour, sur le trottoir
        b.box(mat("#23283a", 0.5), -0.4, 0.4, 0.0, 0.05, 0.0, 1.2, 0.02)
        b.box(mat("#fff1d6", 0.8, glow=0.35), -0.36, 0.36, -0.012, 0.0, 0.1, 1.16, 0)
    for line, size, z in (("LE SOLEIL", 0.145, 1.0), ("30 cr", 0.27, 0.69), ("par mois", 0.14, 0.39)):
        text(line, mat("#8a2f1a", 0.7), size, (-0.42, 0.3 - 0.02 - z * 0.1, z), (math.pi / 2 - math.radians(6), 0, 0), 0.004)
    light("AREA", (-1.9, 0.7, 1.5), "#ffc27a", 110, (2.8, 1.5), (math.radians(80), 0, math.pi))
    put(b, "passante", -1.55, 0.1, {"yaw": 196, "head": (-14, 4, 0), "arms": (10, 20, 46, 70)})
    put(b, "voisine", 1.0, 0.75, {"yaw": -34, "head": (-22, 6, 0), "arms": (16, 50, 30, 60)}, collar="echarpe", scarf="#5a5470")
    put(b, "ana", 0.5, 0.45, {"yaw": -48, "head": (-20, -2, 0), "mood": "inquiet", "arms": (20, 70, 20, 70)})
    b.cylinder(mat("#efe7d8", 0.6), 0.98, 0.2, 0, 0.2, 0.07, sides=18)
    b.sphere(mat("#ffb04a", glow=22), 0.98, 0.2, 0.28, 1, 10, 12, (0.03, 0.03, 0.07))
    light("POINT", (0.98, 0.1, 0.34), "#ff9a3d", 7, 0.06)
    light("SUN", (0, 0, 9), "#7f9cff", 1.1, 0.4, aim((0, 0, 0), (-0.5, 0.7, -0.7)))
    b.build()
    shoot("pictures/intro_2", (-0.35, -8.2, 1.35), 0, 42)


def photo(path, frame):
    """Matière qui montre une image du portrait d'un personnage."""
    n = Nodes("photo")
    image = bpy.data.images.load(path)
    uv = n("VectorMath", {"operation": "MULTIPLY_ADD"}, _0=n("TexCoord").outputs["UV"], _1=(1 / 3, 1, 1), _2=(frame / 3, 0, 0))
    tex = n("TexImage", {"image": image}, Vector=uv)
    return n.done(Base_Color=n.mix(tex.outputs["Alpha"], "#7f8fb8", tex), Roughness=0.7)


def intro_3(_name):
    """Inès a disparu : l'affiche sur le mur, et son frère devant."""
    reset(SPP, sky="#27305a", sky_strength=0.45, exposure=0.5, glow=0.8)
    b, r = Builder(), rng("briques")
    for row in range(44):
        for k in range(-22, 23):
            x = k * 0.42 + (row % 2) * 0.21
            b.box(mat(r.choice(["#6d4c4f", "#77535a", "#644650", "#7d5a58"]), 0.85), x + 0.012, x + 0.408, r.uniform(0.985, 1.0), 1.2, row * 0.16 + 0.01, row * 0.16 + 0.15, 0.012)
    b.box(mat("#3a3040", 0.95), -10, 10, 1.02, 1.3, 0, 8, 0)
    for k in range(-9, 9):
        for q in range(-7, 2):
            b.box(mat(r.choice(["#4a4d5e", "#525567"]), 0.25), k + 0.01, k + 0.99, q * 0.8 + 0.01 + 0.2, q * 0.8 + 0.99, -0.1, 0, 0.012)
    paper = mat("#f6f0e2", 0.8)
    for x, z, lean in ((-2.6, 1.5, 4), (2.3, 1.9, -5), (-4.2, 2.3, -3), (4.0, 1.2, 6)):  # affiches d'HELIA
        with b.within(move(x, 0.97, z), turn("Y", lean)):
            b.box(mat("#ffb43a", 0.7, glow=0.15), -0.45, 0.45, -0.01, 0.01, -0.62, 0.62, 0)
            helia(b, 0, -0.02, 0.12, 0.3, 0.3)
    with b.within(move(0.06, 0.95, 2.02), turn("Y", -1.5)):
        b.box(paper, -0.78, 0.78, -0.012, 0.012, -1.02, 1.02, 0)
        b.box(mat("#d8d0bc", 0.8), -0.56, 0.56, -0.014, -0.01, -0.52, 0.64, 0)
        for x in (-0.7, 0.7):
            b.box(mat("#cfd6e6", 0.4, alpha=0.8), x - 0.1, x + 0.1, -0.02, -0.012, 0.94, 1.06, 0)
    ink = mat("#b3262e", 0.6)
    tilt = (math.pi / 2, math.radians(-1.5), 0)
    text("DISPARUE", ink, 0.3, (0.08, 0.937, 2.83), tilt, 0.002)
    text("INÈS", mat("#23283a", 0.6), 0.3, (0.04, 0.937, 1.32), tilt, 0.002)
    text("Employée d'HELIA", mat("#5a6078", 0.6), 0.13, (0.035, 0.937, 1.12), tilt, 0.002)
    plane = bpy.data.meshes.new("photo")
    plane.from_pydata([(-0.53, 0, -0.55), (0.53, 0, -0.55), (0.53, 0, 0.55), (-0.53, 0, 0.55)], [], [(0, 1, 2, 3)])
    layer = plane.uv_layers.new()
    for corner, uv in zip(layer.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
        corner.uv = uv
    plane.materials.append(photo(os.path.join(ROOT, "build/art/portraits/ines.png"), 1))
    add(plane, "photo", (0.065, 0.934, 2.08), (0, math.radians(-1.5), 0))
    put(b, "kael", -0.95, -0.35, {"yaw": 160, "head": (14, -10, 0), "arms": (2, 10, 2, 12)})
    light("SPOT", (0.6, -2.2, 6.2), "#ffe0ae", 900, 0.35, aim((0.6, -2.2, 6.2), (0.05, 0.9, 1.7)), spot_size=math.radians(46), spot_blend=0.7)
    light("SUN", (0, 0, 9), "#6f8cff", 0.9, 0.4, aim((0, 0, 0), (0.7, 0.5, -0.6)))
    light("SUN", (0, 0, 9), "#ff5fbb", 0.8, 0.4, aim((0, 0, 0), (-0.95, 0.2, -0.3)))
    b.build()
    shoot("pictures/intro_3", (0, -7.6, 1.95), 0, 42)


def intro_4(_name):
    """Kael, son scooter et un dernier colis qui brille."""
    reset(SPP, exposure=0.5, glow=0.8)
    sky(*NIGHT, strength=0.9, stars=0.6)
    bay(0.3)
    haze(255, "#54406e", 0.5, 26, 0.5)
    haze(330, "#6a4a78", 0.6, 46, 0.55)
    b = Builder()
    pier(b)
    put(b, "kael", -0.62, -1.2, {"yaw": 6, "head": (4, 18, 0), "mood": "inquiet", "arms": (28, 54, 28, 54), "out": (2, 2)})
    with b.within(move(-0.57, -1.56, 0.5), turn("Z", 6), Matrix.Scale(0.78, 4), move(0, -0.67, 0)):
        PROPS["colis"][0](b, 0)
    light("POINT", (-0.57, -1.62, 1.06), "#ffc66a", 5, 0.1)
    prop(b, "scooter", 1.28, -0.5, spin=-16)
    prop(b, "caisse", -2.3, 0.3)
    backlight(key=2.2, fill=1.5)
    light("AREA", (-1.5, -5.5, 3.2), "#b9c8ff", 90, 2.5, aim((-1.5, -5.5, 3.2), (0, -1, 0.9)))
    b.build()
    shoot("pictures/intro_4", (0, -7.6, 1.3), 0, 42)


DAWN = ((0.0, "#ffd9a0"), (0.05, "#ffb478"), (0.16, "#f58a8a"), (0.34, "#8f78b8"), (0.7, "#4a66b0"), (1.0, "#2f4a94"))


def sunrise(height, size=30, strength=4.5):
    """Le soleil libre, qui monte derrière la ville."""
    b = Builder()
    b.sphere(mat("#ffdc86", glow=strength), 0, 900, height, size * 3, 28, 40)
    b.build()


def fin_soleil(_name):
    """Le premier matin : toute la ville est sortie en pyjama."""
    reset(SPP, exposure=0.25, glow=0.8)
    sky(*DAWN, strength=1.0)
    bay(0.06, 0.0, "matin")
    sunrise(95)
    for y, color, top in ((255, "#ffb07a", 26), (330, "#ffc08a", 46), (410, "#ffd09a", 74)):
        haze(y, color, 0.9, top, 0.62)
    b = Builder()
    pier(b)
    blue, rose, mint = ({"top": ("veste", c), "hem": c, "pants": c, "shoes": s, "trim": "#ffffff", "trim_glow": 0} for c, s in (("#8fb4e8", "#f0c8d8"), ("#f0a8c0", "#ffffff"), ("#9ad8bc", "#e8b070")))
    put(b, "kael", 0.0, 0.0, {"yaw": 180, "head": (0, -8, 0)})
    put(b, "passant", -1.0, 0.6, {"yaw": 172, "head": (-8, -6, 0), "arms": (10, 30, 150, 60)}, **blue)
    put(b, "achour", 0.95, 0.5, {"yaw": 184, "head": (8, -6, 0)})
    put(b, "voisine", 1.75, 0.9, {"yaw": 188, "head": (10, -8, 0)}, **rose)
    put(b, "gamin", -1.65, 0.3, {"yaw": 170, "arms": (150, 14, 150, 14), "out": (38, 38), "head": (0, -12, 0)}, **mint)
    light("SUN", (0, 0, 9), "#ffb060", 6.0, 0.06, aim((0, 0, 0), (0.06, -0.95, -0.28)))
    light("SUN", (0, 0, 9), "#9fb0ff", 1.2, 0.6, aim((0, 0, 0), (-0.35, 0.75, -0.6)))
    b.build()
    shoot("pictures/fin_soleil", EYE, 0, 45)


def fin_ines(_name):
    """Il fait encore nuit, mais Inès est rentrée."""
    reset(SPP, exposure=0.55, glow=0.8)
    sky(*NIGHT, strength=0.9, stars=1.0)
    bay(0.34, 0.9)
    haze(255, "#54406e", 0.5, 26, 0.5)
    haze(330, "#6a4a78", 0.6, 46, 0.55)
    b = Builder()
    pier(b)
    put(b, "kael", -0.42, 0.1, {"yaw": 166, "head": (-26, -2, 0), "arms": (6, 16, 6, 16)})
    put(b, "ines", 0.34, 0.1, {"yaw": 190, "head": (24, -2, -6), "arms": (6, 16, 6, 16)})
    with b.within(move(1.0, 0.2, 0)):
        cat(b, {"yaw": 200, "tail": 0.6})
    lueur(b, 0.02, 0.2, 1.72)
    for x0 in (-7, 0):  # guirlande entre deux mâts
        points = [(x0 + 7 * t, 2.6, 2.9 - 0.9 * math.sin(math.pi * t)) for t in (k / 14 for k in range(15))]
        b.tube(mat("#23283a", 0.6), points, 0.012)
        for p in points[1:-1]:
            b.sphere(mat("#ffb45a", glow=14), p[0], p[1], p[2] - 0.07, 0.055, 8, 12)
    backlight("#ffb870", key=1.9, fill=1.1)
    light("AREA", (0, 1.2, 3.4), "#ffb45a", 120, 2.5, (0, 0, 0))
    b.build()
    shoot("pictures/fin_ines", EYE, 0, 45)


def fin_ensemble(_name):
    """Chaque fenêtre porte un morceau de soleil, et le jour se lève."""
    reset(SPP, exposure=0.35, glow=0.8)
    sky((0.0, "#ffbe86"), (0.08, "#e8828a"), (0.22, "#6f5aa0"), (0.5, "#2a3478"), (1.0, "#141c4a"), strength=0.95, stars=0.5)
    bay(0.95, 0.0, "fete")
    sunrise(165, 26)
    for y, color, top in ((255, "#c07a86", 26), (330, "#e09a86", 46), (410, "#ffb088", 74)):
        haze(y, color, 0.8, top, 0.5)
    b, r = Builder(), rng("lueurs")
    for _ in range(260):  # un petit morceau de soleil par personne
        d = r.uniform(14, 240)
        x, z = r.uniform(-0.5, 0.5) * d, (r.uniform(0.0, 1.0) ** 1.4) * d * 0.42
        b.sphere(mat("#ffcf7a", glow=20), x, d, z, 0.03 + d * 0.0028 * r.uniform(0.5, 1.1), 6, 8)
    pier(b)
    up = {"arms": (6, 16, 155, 12), "out": (10, 34)}
    put(b, "ines", 0.34, 0.0, {"yaw": 186, "head": (16, -8, 0), **up})
    put(b, "kael", -0.4, 0.0, {"yaw": 174, "head": (-16, -8, 0), "arms": (155, 12, 6, 16), "out": (34, 10)})
    put(b, "mira", 1.15, 0.5, {"yaw": 190, "head": (8, -10, 0), **up})
    put(b, "lou", -1.15, 0.5, {"yaw": 172, "head": (-6, -12, 0), "arms": (150, 10, 150, 10), "out": (38, 38)})
    put(b, "orso", 2.0, 0.9, {"yaw": 190, "head": (8, -8, 0)})
    put(b, "achour", -1.9, 0.8, {"yaw": 170, "head": (-8, -8, 0), **up})
    light("SUN", (0, 0, 9), "#ffb060", 5.0, 0.06, aim((0, 0, 0), (0.06, -0.95, -0.36)))
    light("SUN", (0, 0, 9), "#8f9cff", 1.1, 0.6, aim((0, 0, 0), (-0.35, 0.75, -0.6)))
    b.build()
    shoot("pictures/fin_ensemble", EYE, 0, 45)


def app_icon(_name):
    """Icône de l'application : le soleil captif dans sa couronne. finish.py y ouvre la cassure."""
    reset(SPP, "#8fa0d8", 0.6, exposure=0.2, glow=0.8)
    b = Builder()
    gold = mat("#e0a038", 0.28, 0.85)
    n = Nodes("soleil d'icône")
    height = n("MapRange", Value=n("SeparateXYZ", Vector=n("TexCoord").outputs["Object"]).outputs["Z"], From_Min=-1.0)
    b.sphere(n.done(Base_Color="#000000", Roughness=1.0, Emission_Strength=1.15,
                    Emission_Color=n.ramp(height, (0.08, "#ff2f4e"), (0.45, "#ff7a14"), (0.9, "#ffd23e"))), 0, 0, 0, 1.0, 48, 64)
    for a in (45, 135, 225, 315):  # de trois quarts : aucune griffe ne cache le milieu
        with b.within(turn("Z", a)):
            b.limb(gold, [(0, -0.62, -1.42), (0, -1.2, -0.95), (0, -1.36, -0.1), (0, -1.08, 0.72), (0, -0.86, 1.0)], [0.17, 0.16, 0.13, 0.085, 0.015], 16, 8)
    b.cylinder(gold, 0, 0, -1.62, -1.34, 0.78, 0.7, 48)
    b.cylinder(mat("#ffcf7a", glow=3), 0, 0, -1.5, -1.44, 0.765, sides=48)
    light("SUN", (0, 0, 9), "#fff0dc", 3.0, 0.25, aim((0, 0, 0), (0.6, 0.9, -0.8)))
    light("SUN", (0, 0, 9), "#45b8ff", 4.0, 0.2, aim((0, 0, 0), (1.0, -0.4, -0.1)))
    light("SUN", (0, 0, 9), "#ff5fbb", 4.0, 0.2, aim((0, 0, 0), (-1.0, -0.4, -0.1)))
    b.build()
    shoot("icon", (0, -18, 0.55), 2.8, 17.0, 1024, 1024, transparent=True)


# --- Décors de combat -------------------------------------------------------------------

# carte : case sous les pieds de l'adversaire, pose plus sombre que la carte (les combattants ressortent),
# décors (nom, image, écart x, écart y, rotation)
STAGES = {
    "quai": ((22.0, 6), -0.35, [("lampadaire", 1, -3.4, 2.0, 0), ("conteneur", 1, 4.6, 1.2, 0), ("caisse", 0, -4.6, 0.9, 0)]),
    "neons": ((28.0, 11.2), -0.45, [("lampadaire", 1, -4.4, 1.6, 0), ("holo_pub", 1, 3.9, 2.0, 0), ("distributeur", 0, -3.0, 2.4, 0)]),
    "metro": ((26.0, 11), -1.0, [("banc", 0, 3.4, 2.1, 0), ("distributeur", 0, -3.9, 2.2, 0)]),
    "hopital": ((31.6, 6), -0.2, [("lit", 1, -3.6, 1.2, 0), ("lit", 0, 3.8, 1.2, 0), ("moniteur", 0, -1.7, 1.9, 0), ("moniteur", 0, 2.0, 1.9, 0)]),
    "nef": ((19.0, 6), -0.3, [("cierge", 1, -3.0, 1.5, 0), ("cierge", 3, 3.0, 1.5, 0), ("cierge", 5, 4.6, 0.9, 0)]),
    "tour": ((17.0, 5), -0.2, [("statue", 0, -3.9, 1.6, 0), ("bureau", 0, 4.3, 1.3, 0)]),
}


def battle(name):
    """Rue ou salle d'une carte, à hauteur d'homme ; les pieds de l'adversaire sont à 0,556 de la hauteur (battle_screen.gd)."""
    (cx, cy), dim, decor = STAGES[name]
    maps.scene(name, SPP)
    bpy.context.scene.view_settings.exposure += dim
    x, y = cx, ground(cy)
    b = Builder()
    if name in ("quai", "neons"):
        sky((0.0, "#4a3a6a"), (0.12, "#262a58"), (0.4, "#121838"), (1.0, "#080c1e"), strength=0.8)
        walls = [panes("loin %d" % k, c, 0.34, 2.4, (0.55, 0.75)) for k, c in enumerate(("#232b4e", "#1c2444"))]
        city(b, name + "b", x - 60, x + 60, 46, 8, 26, walls, 0.45, x)
        city(b, name + "a", x - 40, x + 40, 24, 4, 13, walls, 0.32, x)
        tower(b, x + 0.6, 62, 10, 6)
    for what, k, dx, dy, spin in decor:
        prop(b, what, x + dx, y + dy, k, spin)
    b.build()
    if name in ("quai", "neons"):
        haze(23, "#4a3a66", 0.5, 9, 0.5, 0)
        haze(45, "#5a4474", 0.6, 20, 0.5, 0)
    light("AREA", (x, y - 1.0, 5.0), "#dfe6ff", 60, 5.0)
    shoot("battle/" + name, (x, y - 5.2, 1.1), 9.6, 40, 1920, 1080)


PICTURES = {f.__name__: f for f in (app_icon, title, title_hero, intro_1, intro_2, intro_3, intro_4, fin_soleil, fin_ines, fin_ensemble)}


def scene(name):
    PICTURES[name](name)
