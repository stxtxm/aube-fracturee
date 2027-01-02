"""Combat : le héros et les ennemis. Chaque ennemi est une fonction (b, k) où k est l'image :
0 et 1 repos, 2 attaque, 3 touché. Un modèle regarde vers −y ; la planche le tourne vers le héros."""
import math

from kit import Matrix, Vector, aim, light, mat, move, reset, rng, save, turn
from people import CAST, grid, person, shadow

SHELL, GOLD, STEEL, DARK = ("#f1ede4", 0.35, 0.0, 0.0, 0.5), ("#e0a840", 0.28, 0.9), ("#9aa3b8", 0.3, 0.85), ("#20232e", 0.42, 0.5)


def m(kind):
    return mat(*kind)


def eye(b, at, r, color="#ff4a3d", power=9, ring=True):
    """Œil de machine : lentille lumineuse dans une monture sombre."""
    x, y, z = at
    if ring:
        b.sphere(m(DARK), x, y + r * 0.25, z, 1, 12, 22, (r * 1.3, r * 0.75, r * 1.3))
    b.sphere(mat(color, 0.2, glow=power), x, y, z, 1, 12, 20, (r, r * 0.62, r))
    b.sphere(mat("#ffffff", glow=10), x - r * 0.3, y - r * 0.55, z + r * 0.35, r * 0.16, 6, 8)


def claw(b, base, aim_, size=1.0, open_=25):
    """Pince à deux doigts au bout d'un bras."""
    base, aim_ = Vector(base), Vector(aim_)
    rot = (aim_ - base).to_track_quat("-Y", "Z").to_matrix().to_4x4()
    with b.within(Matrix.Translation(base), rot, Matrix.Scale(size, 4)):
        b.sphere(m(DARK), 0, 0, 0, 0.06, 10, 14)
        for side in (-1, 1):
            with b.within(turn("Z", side * open_)):
                b.limb(m(STEEL), [(0, -0.02, 0), (side * 0.06, -0.12, 0), (side * 0.02, -0.25, 0)], [0.038, 0.034, 0.008], 10, 5, 0.7)


def arm(b, points, r=0.045, material=None):
    b.limb(material or m(STEEL), points, [r] * len(points), 12, 4)
    for q in points[1:-1]:
        b.sphere(m(DARK), *q, r * 1.45, 10, 14)


def drone(b, k):
    with b.within(move(0, 0, 0.75 + (0, 0.05, -0.06, 0.02)[k]), turn("X", (0, 3, 20, -18)[k]), turn("Y", (0, 2, 0, 14)[k])):
        b.sphere(m(SHELL), 0, 0, 0, 1, 20, 30, (0.34, 0.3, 0.22))
        b.sphere(m(DARK), 0, -0.02, -0.03, 1, 16, 28, (0.35, 0.28, 0.14))
        eye(b, (0, -0.27, 0.02), 0.095, "#ff5a3c" if k != 3 else "#7a2a20")
        for side in (-1, 1):
            arm(b, [(side * 0.28, 0, 0.05), (side * 0.48, 0, 0.13)], 0.03)
            ring = [(side * 0.58 + math.cos(math.tau * q / 20) * 0.17, math.sin(math.tau * q / 20) * 0.17, 0.14) for q in range(21)]
            b.limb(m(SHELL), ring, [0.03] * 21, 10, 1)
            b.cylinder(mat("#8fd6ff", 0.2, glow=1.5, alpha=0.35), side * 0.58, 0, 0.135, 0.145, 0.15, sides=24)
            reach = (0.1, 0.12, 0.42, 0.02)[k]
            hand = (side * 0.16, -0.16 - reach, -0.3 + (0.12 if k == 2 else 0))
            arm(b, [(side * 0.16, -0.05, -0.12), (side * 0.22, -0.1 - reach * 0.4, -0.24), hand], 0.026)
            claw(b, hand, (side * 0.1, hand[1] - 1, hand[2] - 0.3), 0.8, 30 if k == 2 else 14)
        b.box(mat("#ffc457", glow=6), -0.1, 0.1, -0.275, -0.25, 0.135, 0.15, 0.002)
        b.limb(m(DARK), [(0.1, 0.1, 0.18), (0.13, 0.13, 0.34)], [0.012, 0.008], 8, 1)
        b.sphere(mat("#ff4a3d", glow=12), 0.13, 0.13, 0.36, 0.02, 6, 8)


def rat(b, k):
    fur, lunge = mat("#4a5064", 0.35, 0.75), (0, 0, 0.16, -0.08)[k]
    with b.within(move(0, -lunge, 0.02), turn("X", (0, 0, 8, -10)[k])):
        b.loft(fur, [(0, 0.42, 0.3, 0.06, 0.06), (0, 0.3, 0.32, 0.2, 0.18)], 20, 2)
        b.sphere(fur, 0, 0.12, 0.33, 1, 16, 24, (0.27, 0.4, 0.25))
        for q in range(4):
            b.limb(m(DARK), [(math.cos(a) * 0.275, 0.3 - q * 0.13, 0.33 + math.sin(a) * 0.255) for a in (math.pi * u / 10 for u in range(11))], [0.014] * 11, 6, 1)
        with b.within(move(0, -0.28, 0.36 + (0, 0.02, 0.05, 0)[k])):
            b.limb(fur, [(0, 0.06, 0), (0, -0.1, -0.01), (0, -0.28, -0.05)], [0.17, 0.14, 0.05], 18, 5)
            jaw = (8, 10, 34, 16)[k]
            with b.within(move(0, -0.05, -0.06), turn("X", jaw)):
                b.limb(m(DARK), [(0, 0, 0), (0, -0.2, -0.02)], [0.07, 0.035], 14, 3, 0.6)
                for side in (-1, 1):
                    b.limb(mat("#f4f0e6", 0.3), [(side * 0.025, -0.2, 0.0), (side * 0.025, -0.21, 0.06)], [0.012, 0.003], 6, 1)
            b.sphere(mat("#2fe6ff", glow=5), 0, -0.33, -0.05, 0.026, 8, 10)
            for side in (-1, 1):
                b.sphere(mat("#ff4a3d", glow=12 if k != 3 else 2), side * 0.085, -0.13, 0.065, 0.028, 8, 12)
                b.sphere(fur, side * 0.13, 0.06, 0.14, 1, 10, 18, (0.085, 0.025, 0.09))
                b.sphere(mat("#ff8a5c", glow=1.5), side * 0.13, 0.04, 0.14, 1, 10, 16, (0.055, 0.014, 0.06))
                for q in (-0.05, 0.0, 0.05):
                    b.limb(m(STEEL), [(side * 0.04, -0.27, -0.04), (side * 0.22, -0.3, q)], [0.004, 0.002], 5, 1)
        for x, y in ((-0.17, -0.12), (0.17, -0.12), (-0.2, 0.28), (0.2, 0.28)):
            b.limb(m(STEEL), [(x, y, 0.2), (x * 1.3, y - 0.05, 0.1), (x * 1.2, y - 0.1, 0.03)], [0.06, 0.036, 0.03], 10, 4)
        wag = (0.2, -0.15, 0.35, -0.3)[k]
        b.limb(mat("#22252f", 0.5), [(0, 0.45, 0.28), (wag * 0.5, 0.68, 0.2), (wag, 0.82, 0.38), (wag * 1.4, 0.78, 0.62)], [0.032, 0.026, 0.022, 0.018], 10, 6)
        b.sphere(mat("#ffc457", glow=10), wag * 1.4, 0.78, 0.64, 0.035, 8, 10)


def collecteur(b, k):
    paint, lean = mat("#d99a22", 0.45, 0.2, coat=0.3), (0, 2, 12, -10)[k]
    for side in (-1, 1):  # chenilles
        b.box(m(DARK), side * 0.62 - 0.17, side * 0.62 + 0.17, -0.55, 0.55, 0.0, 0.36, 0.12)
        for q in range(9):
            b.box(m(STEEL), side * 0.62 - 0.19, side * 0.62 + 0.19, -0.52 + q * 0.12, -0.45 + q * 0.12, 0.33, 0.385, 0.01)
        for q in (-0.34, 0, 0.34):
            with b.within(move(side * 0.8, q, 0.18), turn("Y", 90)):
                b.cylinder(m(STEEL), 0, 0, -0.02, 0.03, 0.12, sides=20)
    with b.within(move(0, 0, 0.4), turn("X", lean)):
        b.box(m(DARK), -0.42, 0.42, -0.34, 0.34, -0.06, 0.14, 0.04)
        b.box(paint, -0.62, 0.62, -0.42, 0.46, 0.12, 0.86, 0.07)
        for q in range(6):  # bandes de chantier
            b._push(m(DARK), [(-0.6 + q * 0.2, -0.425, 0.14), (-0.5 + q * 0.2, -0.425, 0.14), (-0.42 + q * 0.2, -0.425, 0.25), (-0.52 + q * 0.2, -0.425, 0.25)], [(0, 1, 2, 3)])
        b.box(m(DARK), -0.34, 0.34, -0.45, -0.4, 0.34, 0.72, 0.03)
        for q in range(5):
            b.box(m(STEEL), -0.3, 0.3, -0.47, -0.44, 0.38 + q * 0.065, 0.41 + q * 0.065, 0.008)
        with b.within(move(0, -0.08, 0.98), turn("Z", (0, 6, 0, -14)[k])):  # tête
            b.box(m(STEEL), -0.16, 0.16, -0.14, 0.16, -0.14, 0.02, 0.03)
            b.box(paint, -0.27, 0.27, -0.26, 0.24, 0.0, 0.34, 0.06)
            eye(b, (-0.11, -0.27, 0.17), 0.075, "#ff3b30", 12 if k != 3 else 2)
            eye(b, (0.13, -0.27, 0.17), 0.05, "#ff3b30", 12 if k != 3 else 2)
            b.cylinder(m(DARK), 0, 0, 0.33, 0.37, 0.09)
            b.sphere(mat("#ff3b30", 0.2, glow=14 if k in (0, 2) else 5), 0, 0, 0.39, 1, 12, 18, (0.075, 0.075, 0.09))
        for side in (-1, 1):
            raise_ = {0: (0.34, -0.5), 1: (0.3, -0.5), 2: (0.95 if side > 0 else 0.5, -0.78), 3: (0.62, -0.2)}[k]
            elbow, hand = (side * 1.0, -0.12, 0.62), (side * (0.78 if k == 2 else 0.96), raise_[1], raise_[0])
            b.sphere(paint, side * 0.68, 0, 0.68, 0.2, 14, 20)
            arm(b, [(side * 0.68, 0, 0.68), elbow, hand], 0.095)
            claw(b, hand, (side * 0.5, hand[1] - 1.0, hand[2] - 0.5), 2.0, 32 if k == 2 else 16)
        for side in (-1, 1):  # pots d'échappement
            b.cylinder(m(STEEL), side * 0.42, 0.34, 0.84, 1.14, 0.05)
            b.cylinder(m(DARK), side * 0.42, 0.34, 1.12, 1.18, 0.062)


def pub(b, k):
    r = rng("pub", k)
    flash = ("#ff3fa4", "#ffb13b", "#ff2e63", "#6a4bd8")[k]
    with b.within(move(0, 0, 0.86 + (0, 0.05, 0, -0.05)[k]), turn("X", (0, 0, 14, -16)[k]), turn("Y", (-4, 3, 0, 12)[k])):
        b.box(m(DARK), -0.52, 0.52, -0.05, 0.08, -0.4, 0.42, 0.07)
        b.box(mat(flash, 0.3, glow=2.1), -0.46, 0.46, -0.07, -0.04, -0.34, 0.36, 0.04)
        white, ink = mat("#ffffff", glow=5), mat("#2a0f2c", 0.5)
        for side in (-1, 1):
            b.sphere(white, side * 0.18, -0.08, 0.13, 1, 12, 18, (0.1, 0.02, 0.12 if k != 3 else 0.03))
            b.sphere(ink, side * 0.18 + 0.02, -0.095, 0.11, 1, 10, 14, (0.045, 0.02, 0.06 if k != 3 else 0.02))
            b.limb(ink, [(side * 0.06, -0.085, 0.25 - (0.05 if k == 2 else 0)), (side * 0.3, -0.085, 0.3)], [0.018, 0.022], 8, 1)
        mouth = [(x, -0.085, -0.1 - 0.13 * (1 - (x / 0.3) ** 2) * (1.5 if k == 2 else 1)) for x in (-0.3, -0.2, -0.1, 0, 0.1, 0.2, 0.3)]
        top = [(x, -0.085, -0.07) for x in (0.3, 0.2, 0.1, 0, -0.1, -0.2, -0.3)]
        if k != 3:
            b._push(ink, mouth + top, [tuple(range(14))])
            for x in (-0.2, -0.1, 0.0, 0.1, 0.2):
                b.box(white, x - 0.042, x + 0.042, -0.1, -0.088, -0.135, -0.073, 0.01)
        else:
            b.limb(ink, [(-0.2, -0.085, -0.16), (0, -0.085, -0.08), (0.2, -0.085, -0.17)], [0.02] * 3, 8, 4)
        for q, (x, z, word, color) in enumerate(((-0.62, 0.3, "-50 %", "#2fe6ff"), (0.62, 0.4, "OUI !", "#ffe14a"), (0.6, -0.32, "1 CLIC", "#7cff6b"))):
            dx = (0, 0.03, 0.1, 0.14)[k] * (1 if x > 0 else -1)
            with b.within(move(x + dx, -0.16 - q * 0.03, z + (0, 0.04, 0.05, -0.1)[k]), turn("Y", r.uniform(-9, 9))):
                b.box(m(DARK), -0.2, 0.2, 0.0, 0.04, -0.1, 0.1, 0.03)
                b.box(mat(color, 0.3, glow=3.2), -0.18, 0.18, -0.012, 0.004, -0.08, 0.08, 0.02)
                for w in range(3):
                    b.box(ink, -0.13, 0.13 - w * 0.06, -0.016, -0.01, 0.03 - w * 0.045, 0.05 - w * 0.045, 0.002)
        b.limb(m(DARK), [(0, 0.04, -0.4), (0, 0.06, -0.52)], [0.1, 0.06], 14, 2)
        b.sphere(mat("#8fd6ff", glow=9), 0, 0.06, -0.58, 1, 10, 14, (0.06, 0.06, 0.1))


HUISSIER = {"id": "huissier", "skin": "#3a3f50", "glare": "#ff4a3d", "top": ("blouse", "#2c2f3e"), "shirt": "#f1ede4", "trim": "#e0a840", "collar": "col", "pants": "#2c2f3e", "shoes": "#14151b", "sole": "#14151b",
            "gloves": "#f1ede4", "length": 0.24, "flare": 0.02, "wide": 1.02, "size": 1.05, "gear": [("cravate", "#c0392b")]}


def huissier(b, k):
    pose = [{"arms": (10, 40, 10, 40)}, {"arms": (12, 46, 12, 46), "out": (13, 13)}, {"arms": (-20, 30, 128, 34), "lean": 14, "legs": (26, 10, -20, 16)}, {"arms": (-40, 20, -30, 20), "lean": -14, "out": (30, 30), "legs": (-12, 10, 10, 6)}][k]
    hands = person(b, {**HUISSIER, "hair": ("ras", "#3a3f50")}, {**pose, "head": (0, -6, (0, 3, 0, 14)[k])})
    with b.within(hands[0]):  # mallette
        b.box(mat("#5a3422", 0.45, coat=0.4), -0.045, 0.045, -0.17, 0.17, -0.3, -0.06, 0.02)
        b.box(m(GOLD), -0.05, 0.05, -0.025, 0.025, -0.12, -0.08, 0.004)
    with b.within(hands[1]):  # tampon « saisi »
        b.cylinder(mat("#7a2a1e", 0.4, coat=0.5), 0, 0, -0.14, 0.02, 0.028)
        b.sphere(mat("#7a2a1e", 0.4, coat=0.5), 0, 0, 0.04, 0.045, 10, 14)
        b.box(m(DARK), -0.1, 0.1, -0.07, 0.07, -0.2, -0.13, 0.012)
        b.box(mat("#ff3b30", glow=4), -0.092, 0.092, -0.062, 0.062, -0.21, -0.198, 0.004)
    with b.within(move(0, 0, 1.03 if k != 2 else 0.98)):
        pass


def ghost(spec, pose, size=1.0):
    def draw(b, k):
        with b.within(move(0, 0, (0.06, 0.1, 0.04, 0.02)[k]), Matrix.Scale(size, 4)):
            return person(b, {"id": "ombre", "skin": "#1a1430", "glare": "#d7b4ff", "top": ("manteau", "#1a1430"), "collar": "col", "pants": "#1a1430", "shoes": "#1a1430", "length": 0.3, "spirit": shadow, **spec}, pose(k))
    return draw


REACH = [{"arms": (34, 30, 30, 34), "lean": 6, "head": (0, 2, 6)}, {"arms": (42, 30, 38, 34), "lean": 8, "head": (0, 0, -5)},
         {"arms": (96, 10, 88, 16), "lean": 20, "head": (0, -14, 0), "legs": (24, 8, -18, 16)}, {"arms": (-30, 20, -22, 30), "lean": -18, "out": (36, 36), "head": (0, 14, 12)}]


def usager(b, k):
    hands = ghost({"hair": ("court", "#1a1430"), "gear": [("cravate", "#1a1430")]}, lambda q: REACH[q])(b, k)
    with b.within(hands[0]):
        b.box(shadow(), -0.04, 0.04, -0.15, 0.15, -0.28, -0.05, 0.02)
    for q in range(5):  # tickets qui volent
        r = rng("ticket", q, k)
        with b.within(move(r.uniform(-0.6, 0.6), r.uniform(-0.3, 0.2), r.uniform(0.2, 1.5)), turn("Z", r.uniform(-60, 60)), turn("X", r.uniform(-50, 50))):
            b.box(mat("#ffe2a8", glow=1.6), -0.06, 0.06, -0.002, 0.002, -0.03, 0.03, 0)


def cables(b, k):
    r = rng("cables", "forme")
    swell, tips = (1.0, 1.05, 1.15, 0.85)[k], ["#2fe6ff", "#ff3fa4", "#ffc457"]
    tones = [mat(c, 0.45, coat=0.3) for c in ("#1f222c", "#2d3242", "#7a2433", "#2a4a6a", "#5a5030")]
    for q in range(34):
        a, reach = math.tau * q / 34 + r.uniform(-0.1, 0.1), r.uniform(0.25, 0.6) * swell
        top = r.uniform(0.35, 0.95) * swell
        bend = r.uniform(-0.8, 0.8)
        points = [(math.cos(a) * 0.1, math.sin(a) * 0.1, 0.1), (math.cos(a) * reach, math.sin(a) * reach * 0.8, top * 0.55), (math.cos(a + bend) * reach * 0.9, math.sin(a + bend) * reach * 0.7, top), (math.cos(a + bend * 1.6) * reach * 1.25, math.sin(a + bend * 1.6) * reach - (0.3 if k == 2 else 0), top * 0.25 + 0.05)]
        b.limb(r.choice(tones), points, [0.045, 0.04, 0.036, 0.03], 10, 7)
    for q in range(4):  # fouets
        side = -1 if q % 2 else 1
        high = (1.15, 1.25, 0.85, 0.7)[k] + q * 0.06
        front_ = (-0.1, -0.15, -0.85, 0.2)[k]
        points = [(side * 0.15, 0, 0.4), (side * (0.45 + q * 0.06), 0, 0.85), (side * (0.5 + q * 0.05), front_ * 0.5, high), (side * 0.35, front_, high - 0.2)]
        b.limb(tones[q % 5], points, [0.05, 0.042, 0.034, 0.024], 10, 8)
        b.sphere(mat(tips[q % 3], glow=13), *points[-1], 0.045, 8, 12)
    eye(b, (0, -0.36 * swell, 0.42), 0.13, "#ffe08a" if k != 3 else "#7a6030", 8)


def controleur(b, k):
    pose = [{"arms": (20, 50, 40, 60), "out": (18, 18)}, {"arms": (24, 54, 46, 62), "out": (21, 21), "head": (0, -3, 3)}, {"arms": (10, 30, 112, 20), "lean": 16, "out": (30, 8)}, {"arms": (-30, 20, -20, 30), "lean": -14, "out": (40, 40), "head": (0, 12, 10)}][k]
    hands = ghost({"hat": ("casquette", "#1a1430", "#1a1430"), "wide": 1.3, "length": 0.42, "flare": 0.1, "gear": [("ceinture", "#1a1430", "#e0a840"), ("logo", "#ffc457", 8)]}, lambda q: pose, 1.35)(b, k)
    with b.within(hands[1], Matrix.Scale(1.25, 4)):  # poinçonneuse géante
        b.box(m(STEEL), -0.04, 0.04, -0.34, 0.05, -0.1, -0.03, 0.015)
        b.box(m(STEEL), -0.04, 0.04, -0.36, 0.05, -0.23, -0.16, 0.015)
        b.box(mat("#ff4a3d", glow=8), -0.03, 0.03, -0.33, -0.27, -0.17, -0.09, 0.004)
    for q in range(3):  # portillons qui tournent autour de lui
        a = (0.3, 0.75, 0.55, 0.1)[k] + math.tau * q / 3
        with b.within(move(0, 0, 0.72), turn("Z", math.degrees(a))):
            b.limb(mat("#ffc457", glow=3.5), [(0.62, 0, 0.05), (1.0, 0, 0)], [0.035, 0.03], 10, 2)
    for q in range(9):
        r = rng("billet", q)
        a = math.tau * q / 9 + k * 0.3
        with b.within(move(math.cos(a) * 1.0, math.sin(a) * 0.5, 0.5 + r.random() * 1.3), turn("Z", r.uniform(-60, 60)), turn("X", r.uniform(-60, 60))):
            b.box(mat("#ffe2a8", glow=2), -0.08, 0.08, -0.002, 0.002, -0.04, 0.04, 0)


def brancard(b, k):
    frame, sheet_ = m(STEEL), mat("#dff3ee", 0.8)
    rear = (0, 2, -24, 10)[k]
    with b.within(move(0, 0.5, 0.16 if k == 3 else 0), turn("X", rear), move(0, -0.5, 0.0)):
        for side in (-1, 1):
            b.limb(frame, [(side * 0.34, -0.7, 0.62), (side * 0.34, 0.7, 0.62)], [0.03, 0.03], 10, 1)
            for y0, y1 in ((-0.5, 0.35), (0.5, -0.35)):
                b.limb(frame, [(side * 0.32, y0, 0.6), (side * 0.32, y1, 0.14)], [0.026, 0.026], 10, 1)
            for y in (-0.38, 0.38):
                with b.within(move(side * 0.34, y, 0.09), turn("Y", 90)):
                    b.cylinder(m(DARK), 0, 0, -0.03, 0.03, 0.09, sides=20)
                    b.cylinder(mat("#2fe6c0", glow=5), 0, 0, -0.032, 0.032, 0.035, sides=14)
        b.box(sheet_, -0.32, 0.32, -0.66, 0.66, 0.64, 0.76, 0.05)
        b.box(mat("#f6fbff", 0.7), -0.24, 0.24, 0.4, 0.64, 0.76, 0.86, 0.05)
        b.limb(mat("#bfe3dc", 0.8), [(0, -0.45, 0.78), (0, 0.0, 0.85), (0, 0.35, 0.8)], [0.24, 0.3, 0.22], 18, 4, 0.5)
        b.box(m(SHELL), -0.3, 0.3, -0.82, -0.62, 0.46, 0.92, 0.07)
        eye(b, (0, -0.83, 0.74), 0.1, "#2fe6c0" if k != 2 else "#ff4a3d")
        b.box(mat("#ff5a6e", glow=5), -0.05, 0.05, -0.83, -0.81, 0.54, 0.56, 0.002)
        b.box(mat("#ff5a6e", glow=5), -0.01, 0.01, -0.83, -0.81, 0.5, 0.6, 0.002)
        for q, side in enumerate((-1, 1, -1, 1)):
            y = -0.3 if q < 2 else 0.25
            out_ = (0.55, 0.6, 0.5, 0.7)[k]
            tip = (side * out_, y - (0.65 if k == 2 else 0.12), (0.95, 1.05, 1.25, 0.4)[k])
            b.limb(leather_strap(), [(side * 0.33, y, 0.7), (side * (out_ + 0.1), y, 0.85), tip], [0.045, 0.045, 0.03], 10, 6, 0.35)
            b.box(m(GOLD), tip[0] - 0.04, tip[0] + 0.04, tip[1] - 0.02, tip[1] + 0.02, tip[2] - 0.04, tip[2] + 0.04, 0.01)


def leather_strap():
    return mat("#7a4a2e", 0.5, coat=0.3)


def perfuseur(b, k):
    with b.within(turn("X", (0, 1, 14, -12)[k])):
        for q in range(5):
            a = math.tau * q / 5
            b.limb(m(STEEL), [(0, 0, 0.14), (math.cos(a) * 0.3, math.sin(a) * 0.3, 0.07)], [0.03, 0.024], 10, 1)
            b.sphere(m(DARK), math.cos(a) * 0.32, math.sin(a) * 0.32, 0.045, 0.045, 8, 12)
        b.limb(m(STEEL), [(0, 0, 0.12), (0, 0, 1.45)], [0.035, 0.03], 12, 1)
        b.sphere(m(SHELL), 0, -0.02, 0.78, 1, 16, 24, (0.2, 0.17, 0.24))
        eye(b, (0, -0.18, 0.83), 0.075, "#a5ff4a" if k != 2 else "#ff4a3d")
        b.limb(m(STEEL), [(-0.36, 0, 1.5), (0, 0, 1.44), (0.36, 0, 1.5)], [0.022] * 3, 10, 4)
        for side, color in ((-1, "#a5ff4a"), (1, "#ff6fb5")):
            x, drop = side * 0.36, (0, 0.02, 0.04, 0.03)[k]
            b.limb(mat(color, 0.15, glow=1.6, coat=1.0), [(x, 0, 1.44 - drop), (x, 0, 1.3 - drop), (x, 0, 1.12 - drop)], [0.05, 0.1, 0.07], 16, 5, 0.6, (1, 0, 0))
            b.limb(m(STEEL), [(x, 0, 1.5), (x, 0, 1.42 - drop)], [0.01, 0.01], 6, 1)
            hand = (side * (0.34 if k != 2 else 0.2), (-0.3, -0.34, -0.85, -0.1)[k], (0.62, 0.68, 0.95, 0.5)[k])
            b.limb(mat(color, 0.2, glow=1.2, coat=1.0), [(x, 0, 1.08 - drop), (side * 0.52, -0.08, 0.88), hand], [0.02, 0.022, 0.02], 10, 7)
            for q in (-1, 0, 1):
                b.limb(m(STEEL), [hand, (hand[0] + q * 0.05, hand[1] - 0.24, hand[2] - 0.1)], [0.022, 0.003], 8, 1)


def anesthesiste(b, k):
    with b.within(move(0, 0, (0, 0.03, -0.06, 0.04)[k]), turn("X", (0, 0, 8, -8)[k])):
        for q, at in enumerate(((0, 0.5, 2.5), (-0.34, 0.42, 2.1), (0.02, 0.2, 1.72))):  # bras articulé venu du plafond
            b.sphere(m(DARK), *at, 0.075, 12, 16)
        b.limb(m(SHELL), [(0, 0.5, 2.5), (-0.34, 0.42, 2.1)], [0.055, 0.055], 14, 1)
        b.limb(m(SHELL), [(0, 0.5, 2.5), (0.06, 0.5, 3.6)], [0.055, 0.055], 14, 1)
        b.limb(m(SHELL), [(-0.34, 0.42, 2.1), (0.02, 0.2, 1.72)], [0.055, 0.055], 14, 1)
        b.sphere(m(SHELL), 0, 0.05, 1.06, 1, 18, 28, (0.34, 0.28, 0.4))
        b.sphere(mat("#2f9c95", 0.5), 0, 0.03, 0.96, 1, 16, 26, (0.35, 0.29, 0.3))
        b.limb(m(DARK), [(0, 0.1, 1.3), (0, 0.12, 1.6)], [0.09, 0.09], 14, 1)
        b.box(mat("#ff5a6e", glow=8), -0.085, 0.085, -0.27, -0.235, 0.93, 0.97, 0.004)
        b.box(mat("#ff5a6e", glow=8), -0.02, 0.02, -0.27, -0.235, 0.865, 1.035, 0.004)
        with b.within(move(0, -0.06, 1.66), turn("X", -74 + (0, 4, -10, 14)[k])):  # scialytique : sa tête, tournée vers nous
            b.cylinder(m(SHELL), 0, 0, -0.07, 0.1, 0.46, 0.3, 36)
            b.cylinder(m(DARK), 0, 0, -0.085, -0.06, 0.43, sides=36)
            for q in range(7):
                a = math.tau * q / 7
                b.sphere(mat("#d9fff2" if k != 2 else "#ffc0b8", glow=9 if k != 3 else 2), math.cos(a) * 0.3, math.sin(a) * 0.3, -0.085, 1, 10, 16, (0.085, 0.085, 0.03))
            b.sphere(m(DARK), 0, 0, -0.07, 1, 12, 22, (0.17, 0.17, 0.07))
            b.sphere(mat("#ff3b30", 0.2, glow=12 if k != 3 else 2), 0, 0, -0.12, 1, 12, 20, (0.1, 0.1, 0.05))
            b.sphere(mat("#ffffff", glow=12), 0.03, 0.04, -0.168, 0.016, 6, 8)
        tools = ["scalpel", "seringue", "pince", "scalpel", "seringue", "pince"]
        for q in range(6):
            side = -1 if q % 2 else 1
            level = q // 2
            reach = (0.0, 0.05, 0.45 if level != 1 else 0.2, -0.15)[k]
            shoulder = (side * 0.28, 0.0, 1.26 - level * 0.18)
            elbow = (side * (0.85 + 0.06 * level), -0.1 - reach * 0.4, 1.62 - level * 0.42 + (0.1 if k == 1 else 0))
            hand = (side * (0.62 - 0.05 * level - (0.15 if k == 2 else 0)), -0.5 - reach, 1.25 - level * 0.36)
            arm(b, [shoulder, elbow, hand], 0.042)
            tip = Vector((hand[0] - side * 0.08, hand[1] - 0.34, hand[2] - 0.12))
            if tools[q] == "scalpel":
                b.limb(m(STEEL), [hand, tip], [0.03, 0.02], 10, 1)
                b.limb(mat("#dffcff", 0.1, 0.9, glow=0.8), [tip, tip + Vector((-side * 0.05, -0.16, -0.03))], [0.045, 0.006], 10, 3, 0.15)
            elif tools[q] == "seringue":
                b.limb(mat("#b07aff", 0.15, glow=2.2, coat=1.0), [hand, tip], [0.055, 0.055], 14, 1)
                b.limb(m(STEEL), [tip, tip + Vector((-side * 0.04, -0.2, -0.05))], [0.01, 0.002], 8, 1)
            else:
                claw(b, hand, tip, 1.1, 20)


def choriste(b, k):
    pose = [{"arms": (52, 74, 52, 74), "out": (-4, -4), "head": (0, -8, 0)}, {"arms": (56, 76, 56, 76), "out": (-2, -2), "head": (0, -12, 4)}, {"arms": (120, 10, 120, 10), "out": (34, 34), "head": (0, -22, 0), "lean": -6}, REACH[3]][k]
    ghost({"hat": ("capuche", "#1a1430"), "top": ("robe", "#1a1430"), "length": 0.44, "flare": 0.09, "gloves": "#1a1430"}, lambda q: pose)(b, k)
    gape = (0.025, 0.035, 0.06, 0.012)[k]
    with b.within(move(0, -0.235 - (0.02 if k == 2 else 0), 1.0 + (0.06, 0.1, 0.1, 0.02)[k])):
        b.sphere(mat("#f3dcff", glow=10), 0, 0, 0, 1, 10, 16, (0.028, 0.02, gape))
    for q in range(4 if k == 2 else 2):  # le chant, en anneaux
        ring = [(math.cos(math.tau * u / 28) * (0.3 + q * 0.13), -0.35 - q * 0.12, 1.06 + math.sin(math.tau * u / 28) * (0.3 + q * 0.13)) for u in range(29)]
        b.limb(mat("#c79bff", glow=2.4, alpha=0.55), ring, [0.009] * 29, 6, 1)


def parefeu(b, k):
    r = rng("parefeu", "briques")
    with b.within(move(0, (0, 0, -0.25, 0.1)[k], 0), turn("X", (0, 1, 10, -10)[k])):
        for row in range(5):
            for col in range(4 if row % 2 else 3):
                x = (col - (1.5 if row % 2 else 1)) * 0.3
                z = 0.12 + row * 0.24
                gap = (0.0, 0.01, 0.03, 0.06)[k]
                b.box(mat(r.choice(["#3a3f52", "#454b60", "#2e3344"]), 0.4, 0.6), x - 0.14 + x * gap, x + 0.14 + x * gap, -0.14, 0.16, z - 0.11 + row * gap * 0.3, z + 0.11 + row * gap * 0.3, 0.025)
                b.box(mat(r.choice(["#ff7a2a", "#ffc457", "#ff4a2a"]), glow=6), x - 0.1 + x * gap, x + 0.1 + x * gap, -0.15, -0.14, z - 0.015 + row * gap * 0.3, z + 0.015 + row * gap * 0.3, 0.002)
        eye(b, (-0.16, -0.17, 0.86), 0.08, "#ffd25a", 12 if k != 3 else 3)
        eye(b, (0.16, -0.17, 0.86), 0.08, "#ffd25a", 12 if k != 3 else 3)
        high = (1.0, 1.15, 1.5, 0.5)[k]
        for q in range(22):  # flammes
            x = -0.62 + 1.24 * q / 21
            h = high * (0.35 + 0.35 * r.random()) * (1.2 - abs(x))
            y = r.uniform(-0.1, 0.1) - (0.2 if k == 2 else 0)
            sway = r.uniform(-0.12, 0.12)
            base = 1.2 if abs(x) < 0.5 else 0.5 + r.random() * 0.5
            b.limb(mat(r.choice(["#ff6a1f", "#ff9a2e", "#ffc64a"]), glow=5), [(x, y, base - 0.1), (x + sway * 0.5, y, base + h * 0.4), (x + sway, y, base + h)], [0.075, 0.055, 0.004], 10, 5)
        for side in (-1, 1):
            hand = (side * 0.72, (-0.2, -0.25, -0.6, 0)[k], (0.55, 0.6, 0.85, 0.4)[k])
            arm(b, [(side * 0.46, 0, 0.72), (side * 0.78, 0, 0.7), hand], 0.06, mat("#454b60", 0.4, 0.6))
            b.sphere(mat("#ff7a2a", glow=7), *hand, 0.1, 10, 16)


def choeur(b, k):
    stone, gold = mat("#3a3358", 0.5, 0.2), m(GOLD)
    for q in range(13):  # tuyaux d'orgue
        x = (q - 6) * 0.17
        h = 2.25 - abs(q - 6) * 0.15 + (0, 0.03, 0.06, -0.04)[k] * (1 if q % 2 else -1)
        b.cylinder(gold, x, 0.3, 0.3, h, 0.072, sides=18)
        b.sphere(gold, x, 0.3, h, 1, 10, 16, (0.072, 0.072, 0.04))
        b.box(mat("#ffe9a8", glow=7 if k != 3 else 2), x - 0.035, x + 0.035, 0.21, 0.24, 0.72, 0.78, 0.004)
    b.box(stone, -1.15, 1.15, 0.05, 0.6, 0.0, 0.62, 0.05)
    b.box(gold, -1.18, 1.18, 0.02, 0.1, 0.56, 0.64, 0.02)
    for q in range(3):  # trois voix, trois masques
        x, y, z = ((-0.66, -0.2, 1.05), (0.0, -0.42, 1.38), (0.66, -0.2, 1.05))[q]
        z += math.sin(q * 2.1 + k * 1.3) * 0.05 + (0.1 if k == 2 else 0)
        nod = (4, -4, -14, 16)[k]
        with b.within(move(x, y - (0.15 if k == 2 else 0), z), turn("X", nod), turn("Y", (q - 1) * (8, 5, 2, 18)[k]), Matrix.Scale(1.25 if q == 1 else 1.0, 4)):
            glow_ = ("#7fd4ff", "#ffd27a", "#ff8ac0")[q]
            b.sphere(mat("#f3efe6", 0.35, coat=0.6), 0, 0, 0, 1, 20, 28, (0.25, 0.14, 0.33))
            for side in (-1, 1):
                b.sphere(mat("#120d1e", 0.4), side * 0.095, -0.115, 0.06, 1, 12, 18, (0.055, 0.035, 0.028 if k != 2 else 0.05))
                b.sphere(mat(glow_, glow=12 if k != 3 else 2), side * 0.095, -0.13, 0.06, 1, 8, 12, (0.022, 0.022, 0.015))
                b.limb(mat(glow_, glow=6), [(side * 0.095, -0.142, 0.02), (side * 0.11, -0.13, -0.16)], [0.007, 0.003], 6, 3)
            b.sphere(mat("#120d1e", 0.4), 0, -0.115, -0.15, 1, 12, 18, (0.05, 0.04, (0.04, 0.055, 0.1, 0.02)[k]))
            halo = [(math.cos(math.tau * u / 32) * 0.36, 0.1, math.sin(math.tau * u / 32) * 0.42) for u in range(33)]
            b.limb(mat(glow_, glow=6 if k != 3 else 1.5), halo, [0.016] * 33, 8, 1)
            for s_ in (-1, 0, 1):  # voile
                b.limb(shadow(), [(s_ * 0.14, 0.06, -0.2), (s_ * 0.2, 0.1, -0.5), (s_ * 0.12, 0.02, -0.85)], [0.14, 0.11, 0.01], 12, 6, 0.5, (1, 0, 0))


def molosse(b, k):
    white, gold = m(SHELL), m(GOLD)
    leap = (0, 0, 0.14, -0.05)[k]
    with b.within(move(0, -leap * 1.6, leap), turn("X", (0, 0, -9, 7)[k])):
        b.limb(white, [(0, 0.45, 0.6), (0, 0.1, 0.58), (0, -0.25, 0.64)], [0.17, 0.19, 0.24], 20, 6)
        b.limb(m(DARK), [(0, 0.3, 0.56), (0, 0.0, 0.52)], [0.16, 0.18], 18, 3)
        for side in (-1, 1):
            b.sphere(gold, side * 0.2, -0.28, 0.66, 1, 12, 18, (0.09, 0.16, 0.16))
            for front_ in (True, False):
                y = -0.3 if front_ else 0.42
                kick = {0: 0, 1: 0, 2: -0.28 if front_ else 0.22, 3: 0.08}[k]
                knee, foot = (side * 0.22, y + (0.06 if front_ else -0.1) + kick * 0.5, 0.32), (side * 0.22, y + kick, 0.04 - leap * (0.3 if front_ else 1))
                b.limb(white, [(side * 0.19, y, 0.55), knee], [0.11, 0.07], 14, 3)
                b.sphere(gold, *knee, 0.065, 10, 14)
                b.limb(m(DARK), [knee, foot], [0.05, 0.045], 12, 2)
                b.sphere(white, foot[0], foot[1] - 0.05, foot[2] + 0.01, 1, 10, 14, (0.075, 0.12, 0.05))
        b.limb(gold, [(0, 0.55, 0.66), (0, 0.72, 0.82), (0, 0.74, 1.02 + (0, 0.05, 0.1, -0.2)[k])], [0.045, 0.035, 0.012], 10, 6)
        with b.within(move(0, -0.52, 0.84 + (0, 0.02, 0.0, -0.06)[k]), turn("X", (4, 0, -6, 16)[k])):
            b.limb(white, [(0, 0.2, -0.1), (0, 0.0, 0.0), (0, -0.14, 0.0)], [0.16, 0.19, 0.15], 20, 5)
            b.limb(white, [(0, -0.1, -0.01), (0, -0.36, -0.03)], [0.13, 0.085], 18, 3)
            with b.within(move(0, -0.04, -0.09), turn("X", (6, 8, 32, 12)[k])):
                b.limb(m(DARK), [(0, 0, 0), (0, -0.28, 0.0)], [0.1, 0.06], 16, 3, 0.55)
                for q in range(5):
                    for side in (-1, 1):
                        b.limb(gold, [(side * 0.055, -0.08 - q * 0.055, 0.02), (side * 0.055, -0.08 - q * 0.055, 0.085)], [0.014, 0.002], 6, 1)
            for side in (-1, 1):
                b.sphere(mat("#ff8a2a", glow=13 if k != 3 else 2), side * 0.1, -0.2, 0.08, 1, 10, 14, (0.04, 0.03, 0.022))
                b.limb(gold, [(side * 0.12, 0.05, 0.12), (side * 0.17, 0.08, 0.3)], [0.055, 0.006], 10, 4, 0.5)
            b.sphere(m(DARK), 0, -0.44, 0.0, 0.035, 8, 12)
        ring = [(math.cos(math.tau * u / 24) * 0.22, -0.4 + math.sin(math.tau * u / 24) * 0.1, 0.72 + math.sin(math.tau * u / 24) * 0.16) for u in range(25)]
        b.limb(mat("#ffc457", glow=5), ring, [0.022] * 25, 8, 1)


SERAPHIN = {"id": "seraphin", "skin": "#f1ede4", "glare": "#ffb02e", "top": ("robe", "#f1ede4"), "collar": "col", "pants": "#e0a840", "shoes": "#e0a840", "trim": "#e0a840", "gloves": "#e0a840", "length": 0.4, "flare": 0.03,
            "wide": 0.95, "gear": [("ceinture", "#e0a840", "#ffe2a0"), ("logo", "#ffc457", 10)]}


def seraphin(b, k):
    pose = [{"arms": (18, 20, 18, 20), "out": (24, 24)}, {"arms": (20, 24, 20, 24), "out": (30, 30)}, {"arms": (98, 6, 98, 6), "out": (8, 8), "lean": 10}, {"arms": (-20, 30, -30, 20), "out": (44, 44), "lean": -16, "head": (0, 14, 10)}][k]
    with b.within(move(0, 0, 0.34 + (0, 0.05, 0.02, -0.08)[k])):
        hands = person(b, {**SERAPHIN, "hair": ("ras", "#f1ede4")}, pose)
        for side in (-1, 1):  # ailes : des lames dorées en éventail
            spread = (1.0, 1.12, 1.3, 0.6)[k]
            for q in range(7):
                a = math.radians((62 - q * 21) * spread)
                root = Vector((side * 0.12, 0.17, 0.72))
                tip = root + Vector((side * math.cos(a) * (1.0 - q * 0.05), 0.1, math.sin(a) * (1.0 - q * 0.05)))
                mid = (root + tip) / 2 + Vector((0, 0.06, 0.03))
                b.limb(m(SHELL) if q % 2 else m(GOLD), [root, mid, tip], [0.035, 0.085, 0.006], 10, 6, 0.22, (0, 0, 1))
        halo = [(math.cos(math.tau * u / 32) * 0.3, 0.08, 1.16 + math.sin(math.tau * u / 32) * 0.3) for u in range(33)]
        b.limb(mat("#ffd27a", glow=8 if k != 3 else 2), halo, [0.016] * 33, 8, 1)
        if k == 2:
            for hand in hands:
                at = (hand @ Vector((0, 0, -0.08)))
                inverse = b.matrix.inverted() @ at
                b.sphere(mat("#fff0c0", glow=16), *inverse, 0.1, 10, 14)


def zenith(b, k):
    gold, core = m(GOLD), mat("#ffb52e", 0.4, glow=(4.2, 5.0, 8.0, 2.0)[k])
    with b.within(move(0, 0, 1.28 + (0, 0.05, 0, -0.06)[k]), turn("X", (0, 0, 8, -10)[k])):
        b.sphere(core, 0, 0.1, 0, 0.6, 24, 34)
        b.sphere(mat("#f6ead0", 0.3, 0.35, coat=0.6), 0, -0.1, 0, 1, 26, 36, (0.56, 0.44, 0.6))  # masque
        for side in (-1, 1):
            b.sphere(mat("#1d1410", 0.4), side * 0.2, -0.47, 0.1, 1, 14, 20, (0.13, 0.09, 0.05 if k != 2 else 0.08))
            b.sphere(mat("#ffdf7a", glow=16 if k != 3 else 3), side * 0.2, -0.5, 0.1, 1, 10, 16, (0.085, 0.07, 0.025 if k != 2 else 0.05))
            b.limb(gold, [(side * 0.05, -0.52, 0.19 if k != 2 else 0.16), (side * 0.2, -0.53, 0.25), (side * 0.38, -0.44, 0.24)], [0.02, 0.035, 0.012], 10, 5)
        b.limb(gold, [(0, -0.53, 0.2), (0, -0.58, 0.04), (0, -0.56, -0.08)], [0.02, 0.035, 0.045], 12, 5)
        smile = 0.0 if k != 3 else -0.07
        b.limb(mat("#8a3a1e", 0.4), [(-0.16, -0.49, -0.24 + smile), (0, -0.52, -0.26), (0.16, -0.49, -0.24 + smile)], [0.014, 0.03, 0.014], 10, 5)
        for q in range(16):  # rayons
            a = math.tau * q / 16 + (0, 0.1, 0.05, 0.16)[k]
            long_ = (0.42 if q % 2 else 0.68) * (1.25 if k == 2 else 1)
            inner, outer = Vector((math.cos(a) * 0.68, 0.12, math.sin(a) * 0.68)), Vector((math.cos(a) * (0.68 + long_), 0.12, math.sin(a) * (0.68 + long_)))
            b.limb(gold if q % 2 else m(SHELL), [inner, (inner + outer) / 2, outer], [0.06, 0.1, 0.006], 10, 5, 0.3, (0, 1, 0))
        for radius, width, glow_ in ((0.7, 0.045, 0), (0.79, 0.014, 8)):
            ring = [(math.cos(math.tau * u / 48) * radius, 0.12, math.sin(math.tau * u / 48) * radius) for u in range(49)]
            b.limb(gold if not glow_ else mat("#ffe9a8", glow=glow_ if k != 3 else 2), ring, [width] * 49, 10, 1)
        for side in (-1, 1):  # mains flottantes
            hand = Vector((side * (1.05, 1.1, 0.75, 1.2)[k], (-0.5, -0.5, -0.95, -0.2)[k], (-0.62, -0.56, -0.2, -0.8)[k]))
            b.sphere(m(SHELL), *hand, 1, 12, 18, (0.15, 0.13, 0.17))
            for q in range(4):
                b.limb(m(GOLD), [hand + Vector(((q - 1.5) * 0.07, -0.06, 0.1)), hand + Vector(((q - 1.5) * 0.1, -0.16, 0.25)), hand + Vector(((q - 1.5) * 0.11, -0.24 - (0.1 if k == 2 else 0), 0.3))], [0.038, 0.032, 0.014], 10, 4)


def nocturne(b, k):
    pose = [{"arms": (20, 30, 46, 50), "out": (14, 16)}, {"arms": (22, 34, 50, 52), "out": (16, 18), "head": (0, -3, 3)}, {"arms": (10, 30, 128, 20), "out": (30, 14), "lean": 14, "twist": -18}, {"arms": (-20, 30, 10, 40), "out": (40, 30), "lean": -14, "head": (0, 12, -8)}][k]
    with b.within(move(0, 0, (0.05, 0.1, 0.05, 0)[k]), Matrix.Scale(1.25, 4)):
        hands = [b.matrix.inverted() @ h for h in person(b, CAST["nocturne"], pose)]
        r = rng("plumes")
        for side in (-1, 1):  # ailes de plumes
            for q in range(11):
                a = math.radians(58 - q * 13 + (0, 4, 16, -14)[k])
                root = Vector((side * 0.14, 0.16, 0.86))
                length = (0.95 - abs(q - 3) * 0.06) * (1.15 if k == 2 else 1)
                tip = root + Vector((side * math.cos(a) * length, 0.1, math.sin(a) * length))
                b.limb(CAST["nocturne"]["spirit"](), [root, (root + tip) / 2 + Vector((0, 0.05, 0.05)), tip], [0.04, 0.085, 0.004], 10, 6, 0.25, (0, 0, 1))
        with b.within(hands[1], turn("X", 86 if k != 2 else 60), turn("Z", 75 if k == 2 else 0)):  # la faux
            b.limb(mat("#2a2a50", 0.4, 0.4), [(0, 0, -0.85), (0, 0, 0.75)], [0.022, 0.022], 10, 1)
            blade = [(0, 0.0, 0.74), (0, -0.28, 0.82), (0, -0.56, 0.72), (0, -0.78, 0.48)]
            b.limb(mat("#dfe4ff", 0.15, 0.6, glow=1.6), blade, [0.05, 0.085, 0.06, 0.004], 10, 7, 0.12, (1, 0, 0))
        for q in range(7):
            with b.within(move(r.uniform(-1, 1), r.uniform(-0.4, 0.4), r.uniform(0.2, 1.7) + k * 0.05), turn("Y", r.uniform(-60, 60))):
                b.limb(CAST["nocturne"]["spirit"](), [(0, 0, -0.07), (0.01, 0, 0), (0, 0, 0.08)], [0.004, 0.022, 0.003], 8, 4, 0.3)


# nom : (fonction, largeur et hauteur du cadre en cases, pixels par image)
FOES = {
    "drone": (drone, 1.9, 320), "rat": (rat, 1.9, 320), "pub": (pub, 1.95, 328), "huissier": (huissier, 1.9, 320), "usager": (usager, 1.9, 320), "cables": (cables, 1.9, 320),
    "brancard": (brancard, 2.0, 320), "perfuseur": (perfuseur, 1.9, 320), "choriste": (choriste, 2.0, 336), "parefeu": (parefeu, 2.5, 380), "molosse": (molosse, 1.9, 320), "seraphin": (seraphin, 2.4, 368),
    "collecteur": (collecteur, 3.2, 564), "controleur": (controleur, 2.7, 512), "anesthesiste": (anesthesiste, 3.0, 568), "choeur": (choeur, 2.9, 512), "zenith": (zenith, 3.1, 548), "nocturne": (nocturne, 2.9, 512),
}


def fight_light():
    """Éclairage de combat : franc de face, contours cyan et magenta plus appuyés."""
    light("SUN", (0, 0, 9), "#fff2e2", 3.0, 0.3, aim((0, 0, 0), (0.45, 0.95, -0.85)))
    light("SUN", (0, 0, 9), "#4fd0ff", 5.0, 0.25, aim((0, 0, 0), (0.95, -0.7, -0.35)))
    light("SUN", (0, 0, 9), "#ff6fc0", 4.2, 0.25, aim((0, 0, 0), (-0.95, -0.65, -0.3)))


def foe(name, samples=48):
    draw, size, px = FOES[name]
    reset(samples, "#8fa0d0", 0.5, exposure=0.3, glow=0.4)
    fight_light()

    def one(b, col, row):
        with b.within(turn("Z", 30)):
            draw(b, col)
    grid(4, 1, (size, size), px / size, math.radians(14), one, size * 0.09)
    save("enemies/%s" % name)


def blaster(b):
    """Le laser de Kael, tenu à une main : canon vers −z de la main (donc droit devant, bras tendu)."""
    b.box(m(DARK), -0.028, 0.028, -0.05, 0.03, -0.1, 0.02, 0.012)
    b.box(m(SHELL), -0.036, 0.036, -0.035, 0.065, -0.36, -0.03, 0.016)
    b.box(mat("#ffc457", glow=9), -0.038, 0.038, 0.0, 0.016, -0.32, -0.09, 0.002)
    with b.within(move(0, 0.015, -0.36)):
        b.cylinder(m(DARK), 0, 0, -0.08, 0.02, 0.03)
        b.cylinder(mat("#fff3c4", glow=12), 0, 0, -0.085, -0.078, 0.02)


HERO_FRAME = 2.0
HERO_POSES = [
    {"arms": (30, 50, 60, 40), "legs": (14, 8, -16, 12), "twist": 8, "head": (0, -2, 0)},
    {"arms": (33, 54, 63, 42), "legs": (14, 10, -16, 14), "twist": 8, "head": (0, -4, 0)},
    {"arms": (-34, 30, 50, 40), "legs": (40, 24, -38, 30), "lean": 20, "head": (0, -16, 0)},
    {"arms": (70, 46, 82, 12), "legs": (20, 12, -24, 14), "lean": -3, "twist": 12, "mood": "dur"},
    {"arms": (76, 40, 92, 2), "legs": (26, 14, -28, 12), "lean": 6, "twist": 14, "mood": "dur"},
    {"arms": (150, 16, 130, 20), "out": (18, 18), "legs": (12, 8, -12, 10), "lean": -6, "head": (0, -14, 0), "mood": "dur"},
    {"arms": (-10, 60, 20, 70), "out": (30, 26), "legs": (-14, 24, 20, 16), "lean": -20, "head": (0, 14, 8), "mood": "inquiet"},
    {"arms": (4, 14, 158, 12), "out": (14, 14), "head": (0, -8, 6), "mood": "content"},
]


def hero(name="kael", samples=48, px=384):
    reset(samples, "#8fa0d0", 0.5, exposure=0.35, glow=0.4)
    fight_light()
    spec = {**CAST[name], "walk": 4}

    def one(b, col, row):
        hands = person(b, spec, {**HERO_POSES[col], "yaw": -78})
        before, b.matrix = b.matrix, Matrix()
        with b.within(hands[1]):
            blaster(b)
        if col == 4:
            tip, origin = hands[1] @ Vector((0, 0.015, -0.45)), before.translation
            e = math.radians(16)
            x = HERO_FRAME / 2 + (tip - origin).x
            up = (tip - origin).z * math.cos(e) + (tip - origin).y * math.sin(e)
            print("CANON du héros, en parts du cadre : (%.3f, %.3f)" % (x / HERO_FRAME, 1 - (up + HERO_FRAME * 0.12) / HERO_FRAME))
        b.matrix = before
    grid(8, 1, (HERO_FRAME, HERO_FRAME), px / HERO_FRAME, math.radians(16), one, HERO_FRAME * 0.12)
    save("hero_battle")
