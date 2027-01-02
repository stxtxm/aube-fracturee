"""Décors posés sur les cartes, obstacles (les cases « arbre ») et icônes.

Repère d'un décor : x centré sur son emprise, y = 0 au bord avant et DEPTH au bord arrière, sol en z = 0.
Chaque fonction reçoit (b, k) où k est l'image demandée (éteint/allumé, fermé/ouvert…).
"""
import math

import bpy
from kit import DEPTH, Builder, Matrix, Nodes, Vector, add, aim, light, mat, move, reset, rng, save, text, top_camera, turn
from people import CAST, person

MID = DEPTH / 2
WHITE, GOLD, STEEL, DARK, BLACK = ("#efebe3", 0.4, 0.0, 0.0, 0.4), ("#e0a840", 0.3, 0.9), ("#98a1b6", 0.35, 0.8), ("#262a37", 0.5, 0.4), ("#12141b", 0.5, 0.2)


def m(kind):
    return mat(*kind)


def ring(b, material, center, radius, width, axis="z", count=32, part=1.0, flat=1.0):
    cx, cy, cz = center
    points = []
    for k in range(count + 1):
        a = math.tau * part * k / count
        c, s = math.cos(a) * radius, math.sin(a) * radius
        points.append({"z": (cx + c, cy + s * flat, cz), "y": (cx + c, cy, cz + s * flat), "x": (cx, cy + c, cz + s * flat)}[axis])
    b.limb(material, points, [width] * (count + 1), 8, 1)


# --- Mobilier courant --------------------------------------------------------------

def borne(b, k):
    """Borne de soin : une colonne claire, un anneau d'aube et une croix."""
    b.cylinder(m(DARK), 0, MID, 0, 0.1, 0.36, 0.32, 28)
    b.cylinder(mat("#ffcf6e", glow=7), 0, MID, 0.1, 0.13, 0.3, sides=28)
    b.loft(m(WHITE), [(0, MID, 0.13, 0.24, 0.2), (0, MID, 0.5, 0.17, 0.15), (0, MID, 1.1, 0.19, 0.16), (0, MID, 1.35, 0.1, 0.09)], 24, 4)
    b.box(mat("#0e1a26", 0.2), -0.12, 0.12, MID - 0.2, MID - 0.14, 0.66, 1.06, 0.02)
    b.box(mat("#ffcf6e", glow=8), -0.085, 0.085, MID - 0.212, MID - 0.2, 0.845, 0.885, 0.003)
    b.box(mat("#ffcf6e", glow=8), -0.02, 0.02, MID - 0.212, MID - 0.2, 0.78, 0.95, 0.003)
    ring(b, mat("#ffdf9a", glow=9), (0, MID, 1.72), 0.27, 0.026, "y")
    b.sphere(mat("#fff0c8", glow=12), 0, MID, 1.72, 0.1, 12, 18)
    for side in (-1, 1):
        b.limb(m(GOLD), [(side * 0.05, MID, 1.35), (side * 0.2, MID, 1.45), (side * 0.2, MID, 1.55)], [0.022] * 3, 8, 5)


def caisse(b, k):
    shell, edge = mat("#3e4a66", 0.45, 0.5), m(STEEL)
    b.box(shell, -0.38, 0.38, 0.34, 0.98, 0.02, 0.5, 0.05)
    for x in (-0.3, 0.3):
        b.box(edge, x - 0.045, x + 0.045, 0.325, 0.99, 0.0, 0.52, 0.015)
    if k == 0:
        b.box(shell, -0.39, 0.39, 0.33, 0.99, 0.5, 0.68, 0.06)
        b.box(edge, -0.4, 0.4, 0.32, 0.36, 0.48, 0.53, 0.01)
        b.box(mat("#ffc457", glow=9), -0.09, 0.09, 0.3, 0.325, 0.42, 0.56, 0.012)
    else:
        with b.within(move(0, 0.98, 0.52), turn("X", -62)):
            b.box(shell, -0.39, 0.39, -0.66, 0.0, 0.0, 0.17, 0.06)
        b.box(mat("#1a1420", 0.9), -0.33, 0.33, 0.4, 0.93, 0.44, 0.505, 0.0)
        b.box(mat("#2fe6ff", glow=1.5), -0.09, 0.09, 0.3, 0.325, 0.36, 0.44, 0.012)


def etal(b, k):
    """Étal de Mira : image 0 derrière la marchande, image 1 devant."""
    wood, cloth_ = mat("#5a3f4e", 0.7), ("#7a35c8", "#c98bff")
    if k == 0:
        for x in (-0.94, 0.94):
            b.cylinder(m(STEEL), x, MID + 0.45, 0, 2.7, 0.035)
        b.box(wood, -0.95, 0.95, MID + 0.5, MID + 0.6, 0.1, 1.95, 0.03)
        for z in (0.95, 1.45):
            b.box(m(DARK), -0.88, 0.88, MID + 0.34, MID + 0.52, z, z + 0.04, 0.01)
        r = rng("etal")
        for z in (0.99, 1.49):
            for q in range(7):
                x = -0.76 + q * 0.25
                color = r.choice(["#2fe6ff", "#ff4fb0", "#ffc457", "#a9ff3a"])
                if r.random() < 0.5:
                    b.box(m(DARK), x - 0.08, x + 0.08, MID + 0.36, MID + 0.46, z, z + 0.16, 0.015)
                    b.box(mat(color, glow=6), x - 0.05, x + 0.05, MID + 0.35, MID + 0.36, z + 0.06, z + 0.09, 0.003)
                else:
                    b.cylinder(mat(color, 0.2, glow=1.8), x, MID + 0.41, z, z + 0.2, 0.045)
        return
    b.box(wood, -0.98, 0.98, 0.2, 0.62, 0.0, 0.72, 0.04)
    b.box(mat("#8a6a78", 0.5), -1.02, 1.02, 0.14, 0.68, 0.72, 0.79, 0.02)
    b.box(mat(cloth_[1], glow=5), -0.96, 0.96, 0.185, 0.2, 0.62, 0.645, 0.003)
    text("MIRA", mat("#ffd6ff", glow=6), 0.46, b.matrix @ Vector((0, 0.18, 0.36)))
    for x, color in ((-0.7, "#2fe6ff"), (-0.3, "#ffc457")):  # lasers en vitrine
        b.box(m(WHITE), x - 0.14, x + 0.14, 0.34, 0.4, 0.84, 0.92, 0.015)
        b.box(m(DARK), x + 0.02, x + 0.08, 0.35, 0.39, 0.78, 0.86, 0.01)
        b.box(mat(color, glow=8), x - 0.12, x + 0.04, 0.33, 0.335, 0.87, 0.89, 0.003)
    for q, color in enumerate(("#ff5a6e", "#35f0a0", "#ffc457")):
        b.cylinder(mat(color, 0.15, glow=1.6), 0.25 + q * 0.14, 0.38, 0.79, 0.97, 0.05)
    for x in (-1.0, 1.0):
        b.cylinder(m(STEEL), x, 0.24, 0, 2.58, 0.032)
    for q in range(10):  # auvent rayé, assez haut pour voir la marchande
        x0, x1 = -1.08 + q * 0.216, -1.08 + (q + 1) * 0.216
        cloth = mat(cloth_[0] if q % 2 else "#e9dcf7", 0.8)
        b._push(cloth, [(x0, MID + 0.55, 2.78), (x1, MID + 0.55, 2.78), (x1, 0.12, 2.54), (x0, 0.12, 2.54), (x0, 0.1, 2.41), (x1, 0.1, 2.41)], [(0, 1, 2, 3), (3, 2, 5, 4)])
    for q in range(9):
        b.sphere(mat(("#ffc457", "#ff8ad0", "#8fe8ff")[q % 3], glow=9), -0.96 + q * 0.24, 0.1, 2.36 - 0.04 * math.sin(q * 1.57), 0.034, 8, 10)


def terminal(b, k):
    b.box(m(DARK), -0.2, 0.2, MID - 0.12, MID + 0.12, 0, 0.07, 0.02)
    b.box(m(STEEL), -0.045, 0.045, MID - 0.04, MID + 0.04, 0.05, 0.9, 0.015)
    with b.within(move(0, MID - 0.03, 1.2), turn("X", -14)):
        b.box(m(DARK), -0.42, 0.42, -0.04, 0.06, -0.3, 0.3, 0.04)
        b.box(mat("#2fb8ff", 0.3, glow=1.7), -0.37, 0.37, -0.055, -0.038, -0.25, 0.25, 0.02)
        for q, w in enumerate((0.5, 0.62, 0.4)):
            b.box(mat("#eafaff", glow=6), -0.3, -0.3 + w, -0.062, -0.055, 0.13 - q * 0.13, 0.17 - q * 0.13, 0.003)


def scooter(b, k):
    body, seat = mat("#e8932c", 0.3, 0.1, coat=0.8), mat("#1d2029", 0.6)
    for x in (-0.62, 0.6):
        ring(b, mat("#15171e", 0.8), (x, MID, 0.24), 0.19, 0.06, "y", 24)
        b.sphere(m(STEEL), x, MID, 0.24, 1, 10, 16, (0.11, 0.05, 0.11))
    b.limb(body, [(-0.5, MID, 0.4), (-0.2, MID, 0.24), (0.15, MID, 0.25), (0.35, MID, 0.45), (0.72, MID, 0.58)], [0.12, 0.13, 0.14, 0.2, 0.13], 14, 6)
    b.limb(body, [(-0.42, MID, 0.35), (-0.5, MID, 0.75), (-0.42, MID, 1.02)], [0.15, 0.13, 0.07], 14, 5)
    b.limb(seat, [(0.1, MID, 0.68), (0.4, MID, 0.72), (0.66, MID, 0.74)], [0.1, 0.13, 0.11], 14, 4, 0.6, (0, 1, 0))
    b.limb(m(STEEL), [(-0.42, MID, 1.0), (-0.36, MID, 1.16)], [0.03, 0.03], 8, 1)
    b.limb(seat, [(-0.34, MID - 0.3, 1.14), (-0.38, MID, 1.17), (-0.34, MID + 0.3, 1.14)], [0.032] * 3, 10, 4)
    b.sphere(mat("#fff0c8", glow=9), -0.56, MID - 0.02, 0.88, 0.075, 10, 16)
    b.box(mat("#2b3040", 0.5), 0.42, 0.98, MID - 0.27, MID + 0.27, 0.84, 1.34, 0.05)
    b.box(mat("#e8932c", 0.5), 0.41, 0.99, MID - 0.28, MID + 0.28, 1.22, 1.38, 0.05)
    b.box(mat("#fff0c8", glow=6), 0.5, 0.9, MID - 0.285, MID - 0.27, 1.0, 1.03, 0.003)
    b.box(mat("#ff4a3d", glow=8), 0.975, 0.99, MID - 0.14, MID + 0.14, 0.9, 0.95, 0.003)
    b.limb(m(STEEL), [(0.1, MID - 0.1, 0.18), (0.16, MID - 0.24, 0.02)], [0.018, 0.018], 6, 1)


def colis(b, k):
    card, tape = mat("#c99a62", 0.85), mat("#ffcf6e", glow=7 if k == 0 else 0.0)
    b.box(card, -0.3, 0.3, 0.42, 0.92, 0, 0.4, 0.015)
    b.box(mat("#f4efe4", 0.8), -0.2, 0.02, 0.405, 0.42, 0.12, 0.28, 0.004)
    if k == 0:
        b.box(tape, -0.035, 0.035, 0.41, 0.93, 0.0, 0.408, 0.002)
        b.box(tape, -0.305, 0.305, 0.64, 0.67, 0.0, 0.408, 0.002)
        return
    b.box(mat("#3a2a1c", 0.9), -0.27, 0.27, 0.45, 0.89, 0.39, 0.402, 0)
    for side in (-1, 1):
        with b.within(move(side * 0.3, 0.67, 0.4), turn("Y", side * 118)):
            b.box(card, -0.01, 0.01, -0.25, 0.25, 0, 0.26, 0.004)
    with b.within(move(0, 0.42, 0.4), turn("X", 118)):
        b.box(card, -0.3, 0.3, -0.01, 0.01, 0, 0.2, 0.004)


def conteneur(b, k, w=3.0, height=1.9):
    color = ("#c2542e", "#2b7f95", "#c99526", "#5f8a58", "#a9a7b8")[k]
    paint, dark = mat(color, 0.5, 0.35), mat(color, 0.6, 0.35)
    x0, x1, y0, y1 = -w / 2 + 0.05, w / 2 - 0.05, 0.12, DEPTH - 0.06
    b.box(m(DARK), x0, x1, y0, y1, 0.0, 0.1, 0.01)
    b.box(dark, x0 + 0.04, x1 - 0.04, y0 + 0.05, y1 - 0.04, 0.08, height - 0.04, 0.01)
    count = int(w * 7)
    for q in range(count):  # tôle ondulée
        x = x0 + 0.1 + (x1 - x0 - 0.2) * (q + 0.5) / count
        b.box(paint, x - 0.035, x + 0.035, y0 + 0.02, y0 + 0.08, 0.16, height - 0.12, 0.012)
        b.box(paint, x - 0.035, x + 0.035, y0 + 0.1, y1 - 0.08, height - 0.05, height - 0.015, 0.01)
    for z in (0.05, height - 0.13):
        b.box(paint, x0, x1, y0, y0 + 0.1, z, z + 0.12, 0.015)
    for x in (x0, x1 - 0.1):
        b.box(paint, x, x + 0.1, y0, y0 + 0.1, 0.05, height, 0.015)
    for y in (y0, y1 - 0.08):
        b.box(paint, x0, x1, y, y + 0.08, height - 0.06, height + 0.01, 0.012)
    b.box(mat("#f2eee4", 0.7), x1 - 0.72, x1 - 0.22, y0 + 0.005, y0 + 0.02, height * 0.52, height * 0.74, 0.003)


def lampadaire(b, k):
    on = k == 1
    b.cylinder(m(DARK), 0, MID, 0, 0.12, 0.17, 0.12, 20)
    b.limb(m(DARK), [(0, MID, 0.1), (0, MID, 2.5), (0.05, MID, 2.95), (0.34, MID - 0.02, 3.08)], [0.05, 0.04, 0.035, 0.03], 12, 6)
    b.box(mat("#3a4054", 0.4, 0.5), 0.14, 0.6, MID - 0.13, MID + 0.1, 3.03, 3.13, 0.03)
    b.box(mat("#ffe2a6" if on else "#5a5f70", 0.3, glow=14 if on else 0), 0.18, 0.56, MID - 0.11, MID + 0.08, 3.0, 3.035, 0.005)
    b.box(mat("#ffe2a6" if on else "#3a4054", 0.3, glow=8 if on else 0), 0.18, 0.56, MID - 0.137, MID - 0.128, 3.05, 3.1, 0.003)


def flames(b, x, y, z, size, seed="feu"):
    r = rng(seed)
    for q in range(16):
        a, rad = r.uniform(0, math.tau), r.uniform(0, 0.2) * size
        h = r.uniform(0.3, 0.75) * size * (1.2 - rad / size)
        px, py, sway = x + math.cos(a) * rad, y + math.sin(a) * rad, r.uniform(-0.08, 0.08)
        b.limb(mat(r.choice(["#ff5a1f", "#ff8a2a", "#ffc24a"]), glow=5), [(px, py, z), (px + sway, py, z + h * 0.45), (px - sway * 0.4, py, z + h)], [0.07 * size, 0.055 * size, 0.004], 10, 5)


def brasero(b, k):
    rust = mat("#6a4436", 0.7, 0.5)
    b.cylinder(rust, 0, MID, 0, 0.62, 0.29, 0.3, 26)
    for z in (0.08, 0.34, 0.58):
        ring(b, mat("#8a5a44", 0.6, 0.6), (0, MID, z), 0.3, 0.02)
    b.cylinder(mat("#ff7a2a", glow=7), 0, MID, 0.6, 0.625, 0.26, sides=24)
    for q in range(7):
        a = math.tau * q / 7 + 0.2
        b.box(mat("#ff9a3c", glow=6), math.cos(a) * 0.29 - 0.03, math.cos(a) * 0.29 + 0.03, MID + math.sin(a) * 0.29 - 0.03, MID + math.sin(a) * 0.29 + 0.03, 0.18, 0.24, 0.005)
    flames(b, 0, MID, 0.58, 1.1)


def tente(b, k):
    canvas, inside = mat("#d07a3c", 0.85), mat("#ffc97a", glow=2.6)
    back, front_ = DEPTH - 0.1, 0.12
    top, w = 1.35, 0.95
    b._push(canvas, [(-w, front_, 0), (0, front_, top), (0, back, top), (-w, back, 0), (w, front_, 0), (w, back, 0)], [(0, 1, 2, 3), (4, 5, 2, 1)])
    b._push(inside, [(-w + 0.06, front_ + 0.5, 0), (0, front_ + 0.5, top - 0.08), (w - 0.06, front_ + 0.5, 0)], [(0, 1, 2)])
    for side in (-1, 1):  # pans ouverts
        b._push(mat("#b9652f", 0.85), [(0, front_, top), (side * w, front_, 0), (side * 0.52, front_ - 0.05, 0)], [(0, 1, 2)])
        b.limb(m(STEEL), [(side * w, front_, 0), (side * (w + 0.16), front_ - 0.1, 0.0)], [0.012, 0.012], 6, 1)
    b.limb(mat("#8a4a24", 0.8), [(0, front_ - 0.04, top + 0.01), (0, back, top + 0.01)], [0.03, 0.03], 8, 1)
    b.sphere(mat("#fff0c8", glow=12), 0, front_ + 0.25, 0.82, 0.06, 10, 14)


def distributeur(b, k):
    b.box(mat("#d8335e", 0.35, 0.1, coat=0.6), -0.43, 0.43, 0.42, 1.14, 0.0, 1.98, 0.05)
    b.box(mat("#0d1420", 0.2), -0.36, 0.18, 0.4, 0.43, 0.62, 1.72, 0.02)
    r = rng("canettes")
    for row in range(4):
        b.box(mat("#eafaff", glow=3.5), -0.34, 0.16, 0.392, 0.4, 0.655 + row * 0.265, 0.67 + row * 0.265, 0.002)
        for q in range(4):
            b.cylinder(mat(r.choice(["#2fe6ff", "#ffc457", "#a9ff3a", "#ff8ad0", "#ffffff"]), 0.25, glow=1.5), -0.28 + q * 0.125, 0.4, 0.68 + row * 0.265, 0.86 + row * 0.265, 0.042)
    b.box(mat("#12141b", 0.4), 0.24, 0.37, 0.4, 0.43, 1.0, 1.5, 0.015)
    b.box(mat("#35f0a0", glow=7), 0.265, 0.345, 0.39, 0.4, 1.36, 1.45, 0.004)
    b.box(mat("#12141b", 0.5), -0.3, 0.14, 0.395, 0.43, 0.2, 0.44, 0.02)
    b.box(mat("#fff0f6", glow=4), -0.38, 0.38, 0.4, 0.425, 1.78, 1.92, 0.01)
    text("24/7", mat("#b3204a", 0.5), 0.2, b.matrix @ Vector((0, 0.395, 1.85)), depth=0.006)


def banc(b, k):
    wood = mat("#8a5f42", 0.6)
    for x in (-0.68, 0.68):
        b.box(m(DARK), x - 0.05, x + 0.05, 0.42, 0.98, 0, 0.42, 0.02)
        b.box(m(DARK), x - 0.05, x + 0.05, 0.92, 1.02, 0.3, 0.98, 0.02)
    for q in range(4):
        b.box(wood, -0.92, 0.92, 0.38 + q * 0.14, 0.5 + q * 0.14, 0.42, 0.48, 0.015)
    for z in (0.62, 0.8):
        b.box(wood, -0.92, 0.92, 0.9, 0.96, z, z + 0.13, 0.015)


def message(b, k):
    """Téléphone perdu qui contient un message vocal : il flotte, entouré d'ondes dorées."""
    with b.within(move(0, MID, 0.62), turn("Y", 12), turn("X", -12)):
        b.box(mat("#1a1d28", 0.3, 0.3, coat=0.8), -0.15, 0.15, -0.025, 0.025, -0.28, 0.28, 0.03)
        b.box(mat("#ffcf6e", glow=3.5), -0.125, 0.125, -0.032, -0.024, -0.24, 0.24, 0.012)
        for q, h in enumerate((0.05, 0.12, 0.2, 0.1, 0.16, 0.07)):
            b.box(mat("#5a3410", 0.5), -0.1 + q * 0.037, -0.083 + q * 0.037, -0.037, -0.032, -h / 2, h / 2, 0.003)
    for radius in (0.36, 0.46):
        for side in (0, 0.5):
            pts = [(math.cos(math.tau * (side + u / 60 - 0.1)) * radius, MID, 0.62 + math.sin(math.tau * (side + u / 60 - 0.1)) * radius) for u in range(13)]
            b.limb(mat("#ffdf9a", glow=5), pts, [0.013] * 13, 8, 1)


def fusible(b, k):
    with b.within(move(0, MID, 0.24), turn("Y", 76), turn("X", 12)):
        b.cylinder(mat("#8ff0ff", 0.1, glow=2.6, coat=1.0), 0, 0, -0.2, 0.2, 0.1, sides=20)
        for z0, z1 in ((-0.3, -0.18), (0.18, 0.3)):
            b.cylinder(m(GOLD), 0, 0, z0, z1, 0.125, sides=20)
        b.cylinder(mat("#ffffff", glow=12), 0, 0, -0.18, 0.18, 0.02, sides=8)


def holo_pub(b, k):
    b.cylinder(m(WHITE), 0, MID, 0, 0.2, 0.72, 0.66, 36)
    b.cylinder(m(GOLD), 0, MID, 0.2, 0.26, 0.56, sides=36)
    b.cylinder(mat("#ffcf6e" if k == 0 else "#3a3a44", glow=8 if k == 0 else 0), 0, MID, 0.26, 0.28, 0.48, sides=36)
    if k == 0:
        with b.within(move(0, MID, 0.35), Matrix.Scale(1.55, 4)):
            person(b, CAST["aube"], {"yaw": -8, "arms": (8, 20, 62, 78), "out": (12, 20), "head": (0, -10, 5)})
        for z, r in ((0.6, 0.72), (1.5, 0.78), (2.4, 0.72)):
            ring(b, mat("#ffdf9a", glow=5), (0, MID, z), r, 0.011, count=40)


def tableau(b, k):
    b.box(mat("#55607a", 0.5, 0.4), -0.42, 0.42, 0.62, 1.0, 0.1, 1.7, 0.04)
    b.box(mat("#2b3040", 0.5, 0.3), -0.34, 0.34, 0.6, 0.63, 0.7, 1.6, 0.02)
    for q in range(3):
        x = -0.21 + q * 0.21
        b.box(mat("#12141b", 0.5), x - 0.07, x + 0.07, 0.585, 0.605, 0.85, 1.25, 0.012)
        b.cylinder(mat("#8ff0ff" if k else "#2a2d38", 0.2, glow=3 if k else 0), x, 0.57, 0.9, 1.2, 0.045, sides=14)
        b.sphere(mat("#35f0a0" if k else "#ff4a3d", glow=10), x, 0.585, 1.42, 0.03, 8, 10)
    b._push(mat("#ffc457", 0.5), [(0, 0.595, 0.58), (-0.12, 0.595, 0.36), (0.12, 0.595, 0.36)], [(0, 1, 2)])
    for x in (-0.3, 0.3):
        b.limb(m(DARK), [(x, 0.8, 0.12), (x * 1.3, 0.7, 0.03), (x * 1.6, 0.4, 0.02)], [0.03] * 3, 8, 4)


def grille(b, k):
    """Porte laser : deux montants et des rayons rouges."""
    for side in (-1, 1):
        b.box(m(DARK), side * 0.9 - 0.11, side * 0.9 + 0.11, MID - 0.14, MID + 0.14, 0, 1.9, 0.03)
        b.box(mat("#ff4a3d", glow=8), side * 0.79 - 0.006, side * 0.79 + 0.006, MID - 0.05, MID + 0.05, 0.12, 1.78, 0.002)
        b.box(m(GOLD), side * 0.9 - 0.13, side * 0.9 + 0.13, MID - 0.16, MID + 0.16, 1.88, 1.98, 0.02)
    for q in range(7):
        b.limb(mat("#ff5a4a", glow=9), [(-0.8, MID, 0.2 + q * 0.25), (0.8, MID, 0.2 + q * 0.25)], [0.014, 0.014], 6, 1)
    b.box(m(DARK), -0.13, 0.13, MID - 0.1, MID + 0.02, 0.82, 1.1, 0.03)
    b.cylinder(mat("#ff4a3d", glow=10), 0, MID - 0.11, 0.9, 1.02, 0.03, sides=12)


def bouche_metro(b, k):
    for side in (-1, 1):
        b.box(mat("#4a5068", 0.6), side * 1.36 - 0.1, side * 1.36 + 0.1, 0.05, DEPTH, 0, 0.5, 0.03)
        b.limb(mat("#2f8f6a", 0.35, 0.7), [(side * 1.36, 0.1, 0.45), (side * 1.36, 0.1, 1.9), (side * 1.1, 0.1, 2.4), (side * 0.6, 0.1, 2.55)], [0.055, 0.05, 0.045, 0.03], 12, 6)
        b.sphere(mat("#ffb04a", glow=11), side * 1.36, 0.06, 2.08, 1, 12, 18, (0.13, 0.13, 0.17))
    b.box(mat("#1f6a50", 0.35, 0.5), -0.72, 0.72, 0.05, 0.16, 2.28, 2.72, 0.05)
    text("MÉTRO", mat("#fff0c8", glow=8), 0.36, b.matrix @ Vector((0, 0.04, 2.5)))
    b.box(mat("#4a5068", 0.6), -1.46, 1.46, DEPTH - 0.04, DEPTH + 0.1, 0, 0.5, 0.03)
    for q, tone in enumerate(("#7d86a3", "#616983", "#464c63", "#2d3245", "#191c29", "#0a0b11")):  # marches qui descendent vers le noir
        y, z = 0.06 + q * 0.22, 0.2 - q * 0.036
        b.box(mat(tone, 0.7), -1.26, 1.26, y, y + 0.22, 0, z, 0.01)
        b.box(mat("#ffcf6e", glow=2.4 - q * 0.45), -1.26, 1.26, y, y + 0.035, z, z + 0.006, 0)


def clinique(b, k):
    """Petite clinique de rue : un module blanc, une croix, un auvent."""
    w, d = 1.42, 2 * DEPTH
    b.box(m(WHITE), -w, w, 0.5, d - 0.1, 0, 2.0, 0.07)
    b.box(mat("#2f9c95", 0.5), -w - 0.01, w + 0.01, 0.48, d - 0.08, 1.55, 1.72, 0.02)
    b.box(mat("#ffe9c4", glow=2.6), -1.1, 0.1, 0.475, 0.5, 0.55, 1.4, 0.02)
    for x in (-0.8, -0.5, -0.2):
        b.box(m(WHITE), x - 0.015, x + 0.015, 0.465, 0.48, 0.55, 1.4, 0.004)
    b.box(mat("#1e4a50", 0.3, 0.3), 0.42, 1.08, 0.47, 0.5, 0.0, 1.38, 0.02)
    b.box(mat("#bafaea", glow=3.5), 0.52, 0.98, 0.46, 0.475, 0.7, 1.25, 0.01)
    for q in range(8):
        x0, x1 = -1.3 + q * 0.18, -1.3 + (q + 1) * 0.18
        b._push(mat("#2f9c95" if q % 2 else "#f4f0e8", 0.8), [(x0, 0.5, 1.56), (x1, 0.5, 1.56), (x1, 0.08, 1.34), (x0, 0.08, 1.34), (x0, 0.07, 1.25), (x1, 0.07, 1.25)], [(0, 1, 2, 3), (3, 2, 5, 4)])
    b.cylinder(m(DARK), 0.75, 1.2, 2.0, 2.3, 0.05)
    b.box(m(DARK), 0.32, 1.18, 1.1, 1.25, 2.22, 3.02, 0.06)
    b.box(mat("#35f0c0", glow=8), 0.42, 1.08, 1.085, 1.1, 2.52, 2.72, 0.01)
    b.box(mat("#35f0c0", glow=8), 0.65, 0.85, 1.085, 1.1, 2.3, 2.94, 0.01)
    for x in (-0.9, -0.3):
        b.box(mat("#8a91a6", 0.45, 0.3), x - 0.22, x + 0.22, 1.3, 1.9, 2.0, 2.24, 0.03)


def poubelles(b, k):
    for x, h, color in ((-0.2, 0.72, "#3f5a50"), (0.22, 0.6, "#4a4f63")):
        b.cylinder(mat(color, 0.6, 0.3), x, MID + 0.05, 0, h, 0.19, 0.22, 20)
        b.cylinder(mat(color, 0.5, 0.4), x, MID + 0.05, h, h + 0.07, 0.24, 0.17, 20)
    b.sphere(mat("#1b1d26", 0.35, coat=0.5), -0.05, 0.36, 0.14, 1, 12, 16, (0.22, 0.17, 0.17))
    b.box(mat("#a3825e", 0.85), 0.16, 0.42, 0.24, 0.46, 0, 0.2, 0.01)


# --- Métro -----------------------------------------------------------------------------

def tourniquet(b, k):
    for side in (-1, 1):
        b.box(m(STEEL), side * 0.4 - 0.09, side * 0.4 + 0.09, 0.3, 1.1, 0, 0.92, 0.04)
        b.box(mat("#35f0a0" if k else "#ff4a3d", glow=8), side * 0.4 - 0.05, side * 0.4 + 0.05, 0.29, 0.3, 0.68, 0.78, 0.005)
        b.box(mat("#ffc457", 0.5), side * 0.4 - 0.095, side * 0.4 + 0.095, 0.29, 1.11, 0.84, 0.9, 0.01)
    if k == 0:
        for a in (0, 120, 240):
            with b.within(move(-0.31, MID, 0.66), turn("X", a)):
                b.limb(m(STEEL), [(0, 0, 0), (0.58, 0, 0.1)], [0.032, 0.028], 10, 1)


def rame(b, k):
    """Vieille rame de métro arrêtée le long du quai."""
    w, d = 2.45, 2 * DEPTH
    b.box(m(DARK), -w + 0.1, w - 0.1, 0.3, d - 0.2, 0.0, 0.22, 0.03)
    b.box(mat("#d9d4c6", 0.5, 0.2), -w, w, 0.18, d - 0.15, 0.2, 1.95, 0.14)
    b.box(mat("#2f7f6a", 0.45, 0.2), -w - 0.005, w + 0.005, 0.17, d - 0.14, 0.34, 0.78, 0.05)
    for q in range(5):
        x = -1.96 + q * 0.98
        lit = q in (1, 3)
        if q in (0, 2, 4):
            b.box(mat("#1f5a4c", 0.4, 0.3), x - 0.24, x + 0.24, 0.15, 0.2, 0.26, 1.62, 0.02)
            b.box(mat("#101722", 0.15), x - 0.15, x + 0.15, 0.14, 0.16, 0.95, 1.5, 0.01)
        else:
            b.box(mat("#ffd28a" if lit else "#101722", 0.15, glow=1.8 if lit else 0), x - 0.36, x + 0.36, 0.15, 0.19, 0.92, 1.55, 0.02)
    for q in range(3):
        b.box(mat("#8a8f9f", 0.5, 0.4), -1.6 + q * 1.3, -0.9 + q * 1.3, 1.0, 1.7, 1.94, 2.06, 0.03)
    r = rng("tags")
    for q in range(5):
        x = r.uniform(-2, 2)
        b.limb(mat(r.choice(["#ff4fb0", "#2fe6ff", "#a9ff3a"]), 0.6), [(x, 0.16, 0.5), (x + 0.15, 0.16, 0.7), (x + 0.28, 0.16, 0.46), (x + 0.42, 0.16, 0.68)], [0.022] * 4, 6, 4)


def archive(b, k):
    b.box(m(DARK), -0.46, 0.46, 0.62, 1.12, 0, 1.9, 0.03)
    r = rng("archives")
    for row in range(4):
        z = 0.12 + row * 0.45
        b.box(mat("#0e1018", 0.8), -0.41, 0.41, 0.6, 0.63, z, z + 0.38, 0.005)
        x = -0.38
        while x < 0.34:
            w = r.uniform(0.06, 0.17)
            h = r.uniform(0.2, 0.34)
            b.box(mat(r.choice(["#b98a4e", "#7f93b0", "#a8554a", "#d9cfb8", "#5f8a7a"]), 0.8), x, min(x + w, 0.39), 0.55, 0.62, z + 0.01, z + h, 0.01)
            x += w + 0.015


def eboulis(b, k):
    r = rng("eboulis")
    for q in range(26):
        x, y, s = r.uniform(-0.45, 0.45), r.uniform(0.15, 1.2), r.uniform(0.1, 0.3)
        with b.within(move(x, y, s * 0.4 + max(0, 0.5 - abs(x)) * r.random()), turn("Z", r.uniform(0, 90)), turn("X", r.uniform(-40, 40))):
            b.box(mat(r.choice(["#6a6a78", "#565868", "#7d7a80"]), 0.9), -s / 2, s / 2, -s / 2, s / 2, -s / 3, s / 3, 0.02)
    for q in range(3):
        b.limb(mat("#8a5a44", 0.6, 0.6), [(r.uniform(-0.3, 0.3), 0.6, 0.3), (r.uniform(-0.5, 0.5), 0.5, 0.95)], [0.018, 0.018], 6, 1)


def key_model(b, scale=1.0):
    """Clé : un anneau d'or, une tige et un petit soleil au centre. L'or luit à peine, pour se détacher d'un sol clair."""
    gold, lit = mat("#f09a14", 0.3, 0.3, glow=0.3), mat("#fff3cf", glow=8)
    with b.within(Matrix.Scale(scale, 4)):
        ring(b, gold, (0, 0, 0.3), 0.2, 0.045, "y", 28)
        b.sphere(lit, 0, 0, 0.3, 0.085, 12, 18)
        for q in range(8):
            a = math.tau * q / 8
            b.limb(gold, [(math.cos(a) * 0.1, 0, 0.3 + math.sin(a) * 0.1), (math.cos(a) * 0.17, 0, 0.3 + math.sin(a) * 0.17)], [0.018, 0.008], 6, 1)
        b.limb(gold, [(0, 0, 0.1), (0, 0, -0.42)], [0.042, 0.038], 12, 1)
        for z, w in ((-0.26, 0.17), (-0.38, 0.13)):
            b.box(gold, 0.0, w, -0.03, 0.03, z - 0.035, z + 0.035, 0.01)


def socle(b, k):
    b.cylinder(m(WHITE), 0, MID, 0, 0.14, 0.62, 0.58, 40)
    b.cylinder(m(GOLD), 0, MID, 0.14, 0.18, 0.5, sides=40)
    b.cylinder(m(WHITE), 0, MID, 0.18, 0.62, 0.3, 0.24, 32)
    b.cylinder(m(GOLD), 0, MID, 0.62, 0.68, 0.32, sides=32)
    b.cylinder(mat("#ffcf6e" if k == 0 else "#4a4650", glow=8 if k == 0 else 0), 0, MID, 0.68, 0.695, 0.25, sides=32)
    if k == 0:
        with b.within(move(0, MID, 1.56), turn("Y", 14), turn("Z", -12)):
            key_model(b, 1.7)
        ring(b, mat("#ffdf9a", glow=4), (0, MID, 1.2), 0.5, 0.01, count=36)


# --- Hôpital -----------------------------------------------------------------------------

def accueil(b, k):
    b.loft(m(WHITE), [(0, MID + 0.15, 0.0, 1.38, 0.5), (0, MID + 0.15, 0.82, 1.42, 0.54)], 40, 1, caps=True)
    b.loft(mat("#2f9c95", 0.4), [(0, MID + 0.15, 0.82, 1.47, 0.59), (0, MID + 0.15, 0.9, 1.47, 0.59)], 40, 1)
    arc = [(math.sin(a) * 1.41, MID + 0.15 - math.cos(a) * 0.535, 0.3) for a in (math.radians(v) for v in range(-80, 81, 10))]
    b.limb(mat("#8ffae0", glow=7), arc, [0.018] * len(arc), 8, 1)
    for x in (-0.6, 0.5):
        b.box(m(DARK), x - 0.24, x + 0.24, MID - 0.02, MID + 0.04, 0.95, 1.3, 0.02)
        b.box(mat("#8ffae0", glow=2.5), x - 0.21, x + 0.21, MID - 0.032, MID - 0.02, 0.98, 1.27, 0.01)
    text("+", mat("#ff5a6e", glow=6), 0.8, b.matrix @ Vector((0, MID - 0.44, 0.55)))


def sleeper(b, x0, x1, y, z):
    """Dormeur sous un drap, tête à gauche, avec le tube qui emporte ses rêves."""
    b.sphere(mat("#c99a78", 0.5, sss=0.2), x0 + 0.16, y, z + 0.1, 1, 12, 16, (0.12, 0.11, 0.11))
    b.sphere(mat("#3a2a26", 0.6), x0 + 0.1, y + 0.02, z + 0.12, 1, 12, 16, (0.11, 0.12, 0.11))
    b.limb(mat("#a8d8d0", 0.85), [(x0 + 0.34, y, z + 0.06), (x0 + 0.6, y, z + 0.1), (x1 - 0.1, y, z + 0.05)], [0.16, 0.19, 0.12], 16, 5, 0.75, (0, 1, 0))


def lit(b, k):
    for x in (-0.82, 0.82):
        for y in (0.35, 1.0):
            b.limb(m(STEEL), [(x, y, 0.05), (x, y, 0.45)], [0.025, 0.025], 8, 1)
            b.sphere(m(DARK), x, y, 0.05, 0.05, 8, 12)
    b.box(m(STEEL), -0.92, 0.92, 0.28, 1.06, 0.4, 0.47, 0.02)
    b.box(mat("#f2f7f6", 0.8), -0.88, 0.88, 0.3, 1.04, 0.47, 0.62, 0.05)
    b.box(mat("#ffffff", 0.75), -0.84, -0.46, 0.38, 0.96, 0.6, 0.72, 0.05)
    b.box(m(WHITE), -0.98, -0.9, 0.28, 1.06, 0.3, 1.05, 0.03)
    b.box(m(WHITE), 0.9, 0.98, 0.28, 1.06, 0.3, 0.8, 0.03)
    if k == 0:
        sleeper(b, -0.8, 0.84, 0.66, 0.66)
        b.limb(mat("#ffd27a", glow=6), [(-0.62, 0.66, 0.86), (-0.6, 0.9, 1.25), (-0.94, 1.1, 1.5)], [0.016, 0.018, 0.018], 8, 6)
        b.sphere(mat("#ffd27a", 0.2, glow=3), -0.94, 1.1, 1.58, 1, 12, 16, (0.1, 0.1, 0.13))
    else:
        b.limb(mat("#a8d8d0", 0.85), [(0.1, 0.5, 0.66), (0.5, 0.8, 0.72), (0.8, 0.5, 0.66)], [0.1, 0.13, 0.08], 12, 5, 0.6)
        b.box(mat("#fff3cf", 0.8), -0.7, -0.52, 0.5, 0.66, 0.725, 0.73, 0)


def moniteur(b, k):
    b.cylinder(m(DARK), 0, MID, 0, 0.05, 0.24, sides=20)
    b.limb(m(STEEL), [(0, MID, 0.05), (0, MID, 1.0)], [0.025, 0.025], 8, 1)
    b.box(m(DARK), -0.34, 0.34, MID - 0.06, MID + 0.06, 0.95, 1.45, 0.03)
    b.box(mat("#0c2a2c", 0.3, glow=0.8), -0.3, 0.3, MID - 0.072, MID - 0.06, 1.0, 1.4, 0.015)
    trace = [(-0.28, 1.2), (-0.14, 1.2), (-0.09, 1.34), (-0.03, 1.06), (0.03, 1.24), (0.1, 1.2), (0.28, 1.2)]
    b.limb(mat("#5affc8", glow=9), [(x, MID - 0.078, z) for x, z in trace], [0.01] * 7, 6, 1)


def berceau(b, k):
    """Capsule de sommeil : vitrée et habitée, ou ouverte et vide."""
    b.box(m(DARK), -0.44, 0.44, 0.12, 1.3, 0, 0.16, 0.05)
    b.box(m(WHITE), -0.42, 0.42, 0.14, 1.28, 0.14, 0.46, 0.1)
    b.box(mat("#9fe8ff", glow=5 if k == 0 else 1), -0.43, 0.43, 0.125, 0.14, 0.26, 0.3, 0.003)
    b.box(mat("#dff6f4", 0.8), -0.33, 0.33, 0.24, 1.18, 0.44, 0.5, 0.05)
    if k == 0:
        b.sphere(mat("#c99a78", 0.5, sss=0.2), 0, 1.0, 0.58, 1, 12, 16, (0.1, 0.11, 0.1))
        b.sphere(mat("#3a2a26", 0.6), 0, 1.07, 0.6, 1, 12, 16, (0.11, 0.1, 0.1))
        b.limb(mat("#a8d8d0", 0.85), [(0, 0.85, 0.53), (0, 0.6, 0.56), (0, 0.3, 0.52)], [0.16, 0.18, 0.12], 16, 5, 0.7, (1, 0, 0))
        b.sphere(mat("#bff2ff", 0.05, glow=0.35, alpha=0.3, coat=1.0), 0, 0.7, 0.44, 1, 18, 28, (0.41, 0.56, 0.44))
        b.limb(mat("#ffd27a", glow=6), [(0.0, 1.14, 0.75), (0.2, 1.3, 1.1), (0.34, 1.34, 1.6)], [0.018] * 3, 8, 6)
    else:
        with b.within(move(0, 1.26, 0.46), turn("X", 62)):
            b.sphere(mat("#bff2ff", 0.05, glow=0.25, alpha=0.3, coat=1.0), 0, 0.5, 0, 1, 18, 28, (0.41, 0.52, 0.2))


# --- Nef et Tour ---------------------------------------------------------------------------

def baie(b, k):
    """Banc d'église devenu serveur."""
    b.box(mat("#2a2638", 0.5, 0.4), -0.96, 0.96, 0.4, 1.0, 0, 0.78, 0.04)
    b.box(mat("#4a3550", 0.6), -0.99, 0.99, 0.36, 1.04, 0.78, 0.86, 0.02)
    r = rng("baie")
    for q in range(6):
        x = -0.8 + q * 0.32
        b.box(mat("#14121e", 0.4), x - 0.13, x + 0.13, 0.385, 0.405, 0.1, 0.7, 0.01)
        for z in range(5):
            b.box(mat(r.choice(["#8a5cff", "#8a5cff", "#2fe6ff", "#ffc457"]), glow=8), x - 0.09, x - 0.09 + r.choice([0.03, 0.06, 0.12]), 0.375, 0.386, 0.17 + z * 0.11, 0.19 + z * 0.11, 0.002)


def cierge(b, k):
    """Grand cierge : bleu, doré, rouge ; éteint puis allumé."""
    color, lit_ = ("#4fb4ff", "#ffc457", "#ff5a5a")[k // 2], k % 2 == 1
    b.cylinder(m(GOLD), 0, MID, 0, 0.08, 0.3, 0.24, 28)
    b.cylinder(m(GOLD), 0, MID, 0.08, 0.62, 0.05, sides=14)
    b.cylinder(m(GOLD), 0, MID, 0.6, 0.68, 0.16, 0.24, 28)
    b.cylinder(mat(color, 0.45, glow=1.3 if lit_ else 0.12, sss=0.3), 0, MID, 0.66, 1.55, 0.13, 0.12, 22)
    for q in range(5):
        a = math.tau * q / 5
        b.limb(mat(color, 0.45, glow=1.3 if lit_ else 0.12), [(math.cos(a) * 0.125, MID + math.sin(a) * 0.125, 1.52), (math.cos(a) * 0.14, MID + math.sin(a) * 0.14, 1.2 - q * 0.05)], [0.03, 0.02], 8, 2)
    b.limb(m(BLACK), [(0, MID, 1.54), (0.01, MID, 1.64)], [0.01, 0.008], 6, 1)
    if lit_:
        b.limb(mat(color, glow=9), [(0, MID, 1.6), (0.02, MID, 1.78), (0, MID, 2.1)], [0.05, 0.085, 0.004], 14, 6)
        b.sphere(mat("#ffffff", glow=12), 0, MID - 0.06, 1.74, 1, 10, 12, (0.03, 0.02, 0.06))


def statue(b, k):
    b.box(m(WHITE), -0.72, 0.72, 0.22, 1.24, 0, 0.42, 0.05)
    b.box(m(GOLD), -0.74, 0.74, 0.2, 1.26, 0.4, 0.47, 0.015)
    gilded = lambda: bpy.data.materials.get("dorure") or Nodes("dorure").done(Base_Color="#e0a840", Metallic=0.9, Roughness=0.3)
    with b.within(move(0, MID, 0.46), Matrix.Scale(1.15, 4)):
        person(b, {**CAST["eve"], "spirit": gilded, "glare": "#ffe9b0", "gear": []}, {"arms": (150, 10, 150, 10), "out": (22, 22), "head": (0, -16, 0)})
    b.sphere(mat("#ffc23c", glow=6), 0, MID - 0.05, 2.52, 0.24, 20, 28)
    for q in range(12):
        a = math.tau * q / 12
        b.limb(m(GOLD), [(math.cos(a) * 0.28, MID - 0.05, 2.52 + math.sin(a) * 0.28), (math.cos(a) * 0.42, MID - 0.05, 2.52 + math.sin(a) * 0.42)], [0.03, 0.004], 8, 1)


def bureau(b, k):
    b.box(m(WHITE), -1.4, 1.4, 0.34, 1.04, 0.66, 0.76, 0.04)
    for x in (-1.2, 1.2):
        b.box(m(WHITE), x - 0.12, x + 0.12, 0.44, 0.96, 0, 0.68, 0.04)
    b.box(mat("#ffcf6e", glow=5), -1.38, 1.38, 0.325, 0.34, 0.695, 0.715, 0.003)
    for x in (-0.7, 0.1):
        b.box(m(GOLD), x - 0.06, x + 0.06, 0.74, 0.82, 0.76, 0.9, 0.01)
        b.box(mat("#ffe2a6", 0.2, glow=1.8, alpha=0.75), x - 0.32, x + 0.32, 0.77, 0.785, 0.9, 1.34, 0.01)
        for q in range(4):
            b.box(mat("#8a5a1a", 0.5), x - 0.25, x + 0.1 - q * 0.05 + (q % 2) * 0.1, 0.76, 0.77, 1.24 - q * 0.08, 1.265 - q * 0.08, 0.002)
    b.cylinder(mat("#d8335e", 0.4), 0.9, 0.64, 0.76, 0.9, 0.05)
    b.box(mat("#f4efe4", 0.8), 0.5, 0.78, 0.46, 0.62, 0.76, 0.79, 0.004)


def ascenseur(b, k):
    """Porte d'ascenseur, à poser dans un mur : image 0 fermée, image 1 ouverte."""
    h = 2.45
    for side in (-1, 1):
        b.box(m(GOLD), side * 0.96 - 0.06, side * 0.96 + 0.06, 0.06, 0.3, 0, h, 0.02)
    b.box(m(GOLD), -1.02, 1.02, 0.06, 0.3, h - 0.08, h + 0.04, 0.02)
    b.box(mat("#1a1822", 0.5), -0.34, 0.34, 0.03, 0.08, h - 0.36, h - 0.14, 0.02)
    b.box(mat("#35f0a0" if k else "#ffb03a", glow=9), -0.06, 0.06, 0.015, 0.03, h - 0.3, h - 0.2, 0.01)
    if k == 0:
        for side in (-1, 1):
            b.box(m(WHITE), min(0.008 * side, 0.9 * side), max(0.008 * side, 0.9 * side), 0.14, 0.22, 0, h - 0.08, 0.01)
            b.box(m(GOLD), min(0.12 * side, 0.2 * side), max(0.12 * side, 0.2 * side), 0.125, 0.14, 0.5, h - 0.7, 0.01)
    else:
        b.box(mat("#fff0c8", glow=3.2), -0.9, 0.9, 0.5, 0.52, 0, h - 0.08, 0)
        b.box(mat("#fff3da", glow=1.4), -0.9, 0.9, 0.0, 0.5, 0, 0.012, 0)
        for side in (-1, 1):
            b.box(m(WHITE), side * 0.86 - 0.06, side * 0.86 + 0.06, 0.14, 0.22, 0, h - 0.08, 0.01)


def soleil(b, k):
    """Le soleil captif : petit, vivant, retenu par des anneaux."""
    n = bpy.data.materials.get("soleil")
    if n is None:
        nodes = Nodes("soleil")
        swirl = nodes("TexNoise", Vector=nodes.position(), Scale=2.6, Detail=8.0, Roughness=0.62, Distortion=1.6)
        color = nodes.ramp(swirl, (0.28, "#ff6a14"), (0.5, "#ffa62b"), (0.68, "#ffd968"), (0.85, "#fff6d8"))
        n = nodes.done(Base_Color="#ffb52e", Roughness=0.6, Emission_Color=color, Emission_Strength=2.6)
    z = 2.15
    b.sphere(n, 0, MID + 0.2, z, 1.25, 40, 56)
    r = rng("protuberances")
    for q in range(9):
        a = r.uniform(0, math.tau)
        c, s = math.cos(a), math.sin(a)
        b.limb(mat("#ff9a2e", glow=3.5), [(c * 1.2, MID + 0.15, z + s * 1.2), (c * 1.55 - s * 0.14, MID + 0.1, z + s * 1.55 + c * 0.14), (c * 1.3 - s * 0.38, MID + 0.15, z + s * 1.3 + c * 0.38)], [0.05, 0.035, 0.02], 10, 6)
    for radius, tilt, spin in ((1.75, 24, 0), (1.95, -32, 20), (2.15, 78, -14)):
        with b.within(move(0, MID + 0.2, z), turn("Z", spin), turn("X", tilt)):
            ring(b, m(GOLD), (0, 0, 0), radius, 0.055, count=72)
            ring(b, mat("#fff0c8", glow=5), (0, 0, 0.0), radius - 0.075, 0.012, count=72)
    for side in (-1, 1):
        b.box(m(WHITE), side * 2.5 - 0.3, side * 2.5 + 0.3, 0.25, 1.2, 0, 1.1, 0.06)
        b.box(m(GOLD), side * 2.5 - 0.33, side * 2.5 + 0.33, 0.22, 1.23, 1.08, 1.18, 0.02)
        b.box(mat("#ffcf6e", glow=7), side * 2.5 - 0.18, side * 2.5 + 0.18, 0.23, 0.25, 0.4, 0.46, 0.004)
        b.limb(mat("#ffdf9a", glow=5), [(side * 2.5, MID, 1.2), (side * 2.1, MID, 1.9), (side * 1.25, MID + 0.1, z)], [0.035, 0.03, 0.025], 10, 6)


# --- L'île ---------------------------------------------------------------------------------

def phare(b, k):
    x, y = 0, DEPTH
    b.cylinder(mat("#b9aa94", 0.9), x, y, 0, 0.35, 1.0, 0.9, 28)
    for q in range(6):
        z0, z1 = 0.3 + q * 0.72, 0.3 + (q + 1) * 0.72
        r0, r1 = 0.74 - q * 0.055, 0.74 - (q + 1) * 0.055
        b.cylinder(mat("#d8432e" if q % 2 else "#f6f1e6", 0.6), x, y, z0, z1, r0, r1, 32)
    top = 0.3 + 6 * 0.72
    b.cylinder(mat("#3a4054", 0.4, 0.5), x, y, top, top + 0.1, 0.6, sides=32)
    ring(b, mat("#3a4054", 0.4, 0.5), (x, y, top + 0.36), 0.56, 0.02)
    for q in range(12):
        a = math.tau * q / 12
        b.limb(mat("#3a4054", 0.4, 0.5), [(x + math.cos(a) * 0.56, y + math.sin(a) * 0.56, top + 0.08), (x + math.cos(a) * 0.56, y + math.sin(a) * 0.56, top + 0.36)], [0.014, 0.014], 6, 1)
    b.cylinder(mat("#ffe9a8", 0.1, glow=6), x, y, top + 0.1, top + 0.66, 0.3, sides=24)
    b.cylinder(mat("#d8432e", 0.5), x, y, top + 0.66, top + 1.05, 0.42, 0.04, 28)
    b.sphere(m(GOLD), x, y, top + 1.08, 0.06, 8, 12)
    b.box(mat("#6a4a34", 0.7), x - 0.2, x + 0.2, y - 0.96, y - 0.6, 0.0, 0.92, 0.06)
    for z in (1.9, 3.1):
        b.box(mat("#3a4a5a", 0.2), x - 0.09, x + 0.09, y - 0.72, y - 0.5, z, z + 0.26, 0.02)


def barque(b, k):
    hull = mat("#2f7fb0", 0.5, coat=0.3)
    rows = []
    for q in range(13):
        t = q / 12
        x = -0.95 + 1.9 * t
        half = 0.36 * math.sin(math.pi * min(max(t * 0.96 + 0.02, 0), 1)) ** 0.6
        rim = 0.42 + 0.16 * abs(t - 0.5) * 2
        rows.append([(x, MID - half, rim), (x, MID - half * 0.7, 0.1), (x, MID, 0.02), (x, MID + half * 0.7, 0.1), (x, MID + half, rim)])
    verts = [v for row in rows for v in row]
    b._push(hull, verts, [(5 * a + c, 5 * a + c + 1, 5 * a + c + 6, 5 * a + c + 5) for a in range(12) for c in range(4)], True)
    for c in (0, 4):
        b.limb(mat("#f4efe4", 0.6), [row[c] for row in rows], [0.03] * 13, 8, 2)
    for x in (-0.35, 0.3):
        b.box(mat("#a8764a", 0.7), x - 0.09, x + 0.09, MID - 0.32, MID + 0.32, 0.32, 0.37, 0.01)
    b.limb(mat("#a8764a", 0.7), [(-0.5, MID - 0.3, 0.5), (0.5, MID + 0.15, 0.46)], [0.022, 0.022], 8, 1)
    b.limb(mat("#a8764a", 0.7), [(0.5, MID + 0.15, 0.46), (0.78, MID + 0.28, 0.45)], [0.05, 0.05], 8, 1, 0.3)


def sortie(angle):
    """Chevrons lumineux au sol, là où la carte s'ouvre sur une autre."""
    def draw(b, k):
        with b.within(move(0, MID, 0), Matrix.Diagonal((1, DEPTH, 1, 1)), turn("Z", angle)):
            for q, strength in enumerate((1.5, 4.0)):
                y = -0.22 + q * 0.28
                b._push(mat("#ffcf6e", glow=strength), [(-0.3, y - 0.14, 0.01), (0, y + 0.14, 0.01), (0.3, y - 0.14, 0.01), (0.3, y, 0.01), (0, y + 0.28, 0.01), (-0.3, y, 0.01)], [(0, 1, 4, 5), (1, 2, 3, 4)])
    return draw


# nom : (fonction, largeur de l'emprise, hauteur de l'image, nombre d'images)
PROPS = {
    "borne": (borne, 1, 3, 1), "caisse": (caisse, 1, 2, 2), "etal": (etal, 2, 4, 2), "terminal": (terminal, 1, 2, 1), "scooter": (scooter, 2, 2, 1), "colis": (colis, 1, 2, 2),
    "conteneur": (conteneur, 3, 3, 3), "lampadaire": (lampadaire, 1, 4, 2), "brasero": (brasero, 1, 2, 1), "tente": (tente, 2, 3, 1), "distributeur": (distributeur, 1, 3, 1), "banc": (banc, 2, 2, 1),
    "message": (message, 1, 2, 1), "fusible": (fusible, 1, 2, 1), "holo_pub": (holo_pub, 2, 4, 2), "tableau": (tableau, 1, 3, 2), "grille": (grille, 2, 3, 1), "bouche_metro": (bouche_metro, 3, 4, 1),
    "clinique": (clinique, 3, 5, 1), "poubelles": (poubelles, 1, 2, 1), "tourniquet": (tourniquet, 1, 2, 2), "rame": (rame, 5, 4, 1), "archive": (archive, 1, 3, 1), "eboulis": (eboulis, 1, 2, 1),
    "socle": (socle, 2, 3, 2), "accueil": (accueil, 3, 3, 1), "lit": (lit, 2, 3, 2), "moniteur": (moniteur, 1, 3, 1), "berceau": (berceau, 1, 3, 2), "baie": (baie, 2, 2, 1), "cierge": (cierge, 1, 3, 6),
    "statue": (statue, 2, 4, 1), "bureau": (bureau, 3, 2, 1), "ascenseur": (ascenseur, 2, 3, 2), "soleil": (soleil, 6, 5, 1), "phare": (phare, 2, 6, 1), "barque": (barque, 2, 2, 1),
    "sortie_haut": (sortie(0), 1, 1, 1), "sortie_bas": (sortie(180), 1, 1, 1), "sortie_gauche": (sortie(90), 1, 1, 1), "sortie_droite": (sortie(-90), 1, 1, 1),
}
FLAT = ("sortie_haut", "sortie_bas", "sortie_gauche", "sortie_droite", "message", "ascenseur")
PAD = 0.25  # marge sous le décor, en cases : le moteur la connaît (prop.gd)


def contact(b, least=0.0):
    """Ombre de contact : une tache sombre aux bords fondus, à la taille de ce qui touche le sol."""
    low = [v for verts, _ in b.parts.values() for v in verts if v[2] < 0.3]
    (x0, x1), (y0, y1) = ((min(v[q] for v in low), max(v[q] for v in low)) for q in (0, 1))
    half = [max((x1 - x0) / 2 - 0.2, least, 0.01), max((y1 - y0) / 2 - 0.2, least, 0.01)]
    n = Nodes("contact %.3f %.3f" % tuple(half))
    axes = n("SeparateXYZ", Vector=n("TexCoord").outputs["Object"])
    out = [n.math("MAXIMUM", n.math("SUBTRACT", n.math("ABSOLUTE", axes.outputs[q]), half[q]), 0) for q in (0, 1)]
    away = n.math("SQRT", n.math("ADD", n.math("MULTIPLY", out[0], out[0]), n.math("MULTIPLY", out[1], out[1])))
    fade = n("MapRange", {"interpolation_type": "SMOOTHSTEP"}, Value=away, _1=0.46, _2=0.0)
    material = n.done(Base_Color="#000000", Roughness=1.0, Alpha=n.math("MULTIPLY", fade, 0.72))
    n.shader.inputs["Specular IOR Level"].default_value = 0.0
    a, c = (v + 0.47 for v in half)
    mesh = bpy.data.meshes.new("contact")
    mesh.from_pydata([(-a, -c, 0), (a, -c, 0), (a, c, 0), (-a, c, 0)], [], [(0, 1, 2, 3)])
    mesh.materials.append(material)
    add(mesh, "contact", ((x0 + x1) / 2, (y0 + y1) / 2, 0.004))


def prop_light():
    light("SUN", (0, 0, 9), "#fff2e2", 2.6, 0.35, aim((0, 0, 0), (0.5, 0.8, -1.0)))
    light("SUN", (0, 0, 9), "#7fd4ff", 2.4, 0.3, aim((0, 0, 0), (0.95, -0.6, -0.5)))
    light("SUN", (0, 0, 9), "#ff9ad2", 1.8, 0.3, aim((0, 0, 0), (-0.95, -0.55, -0.45)))


def strip(draws, w, h, px=96, samples=48, foot=None):
    """Bande d'images vues par la caméra des cartes ; w et h en cases, `foot` : ombre au sol au moins aussi large."""
    reset(samples, "#8fa0d0", 0.62, exposure=0.3, glow=0.45)
    prop_light()
    for k, draw in enumerate(draws):
        b = Builder()
        with b.within(move((k + 0.5) * w, -(h - PAD) * DEPTH, 0)):
            draw(b, k)
        if foot is not None:
            contact(b, foot)
        b.build()
    top_camera(w * len(draws), h, px)


def prop(name):
    draw, w, h, count = PROPS[name]
    wide = 1 if name.startswith("sortie") else w + 1
    strip([draw] * count, wide, h, foot=None if name in FLAT else 0.0)
    save("props/%s" % name)


# --- Obstacles : une bande de variantes par carte ---------------------------------------------

def crates(b, k):
    r = rng("caisses", k)
    for x, y, z, s in ((-0.16, 0.75, 0, 0.56), (0.24, 0.45, 0, 0.42), (-0.1, 0.78, 0.56, 0.42)):
        tone = mat(r.choice(["#a3825e", "#8a6a4c", "#55607a"]), 0.8)
        b.box(tone, x - s / 2, x + s / 2, y - s / 2, y + s / 2, z, z + s, 0.02)
        b.box(mat("#3a2f26", 0.8), x - s / 2 - 0.005, x + s / 2 + 0.005, y - s / 2 - 0.005, y - s / 2 + 0.01, z + s * 0.44, z + s * 0.56, 0.003)


def barrels(b, k):
    for x, y, color in ((-0.2, 0.85, "#2b7f95"), (0.22, 0.75, "#c2542e"), (0.0, 0.42, "#c99526")):
        b.cylinder(mat(color, 0.45, 0.4), x, y, 0, 0.72, 0.19, sides=22)
        for z in (0.06, 0.36, 0.68):
            ring(b, mat(color, 0.4, 0.5), (x, y, z), 0.19, 0.016, count=22)
        b.cylinder(m(DARK), x + 0.06, y, 0.72, 0.735, 0.035, sides=10)


def bollard(b, k):
    b.cylinder(mat("#c99526", 0.5, 0.3), 0, MID, 0, 0.55, 0.17, 0.15, 24)
    b.sphere(mat("#c99526", 0.5, 0.3), 0, MID, 0.58, 1, 14, 20, (0.24, 0.24, 0.13))
    for q in range(4):
        ring(b, mat("#d9c9a6", 0.9), (0, MID, 0.12 + q * 0.065), 0.2, 0.036, count=24)
    b.limb(mat("#d9c9a6", 0.9), [(0.2, MID, 0.12), (0.38, MID - 0.2, 0.04), (0.2, MID - 0.42, 0.03), (-0.1, MID - 0.4, 0.03)], [0.036] * 4, 8, 6)


def blossom(b, x, y, z, colors, seed, size=1.0, lobes=8, leaf=0.085):
    """Feuillage : des grappes de petites boules, plus claires vers le haut."""
    r = rng(seed)
    tones = [mat(c, 0.9, sheen=0.5) for c in colors]
    for _ in range(lobes):
        lx, ly, lz, lr = x + r.uniform(-0.42, 0.42) * size, y + r.uniform(-0.3, 0.3) * size, z + r.uniform(-0.18, 0.42) * size, r.uniform(0.26, 0.4) * size
        for _ in range(54):
            a, c = r.uniform(0, math.tau), r.uniform(-0.6, 1)
            s = math.sqrt(1 - c * c)
            shade = min(len(tones) - 1, max(0, int((c + 0.7) * len(tones) / 1.9 + r.uniform(-0.3, 0.6))))
            b.sphere(tones[shade], lx + math.cos(a) * s * lr, ly + math.sin(a) * s * lr, lz + c * lr, r.uniform(0.6, 1.1) * leaf * size, 8, 12)


def cherry(b, k):
    b.box(mat("#3b4157", 0.5, 0.2), -0.36, 0.36, MID - 0.3, MID + 0.3, 0, 0.3, 0.05)
    b.box(mat("#ff8ad0", glow=5), -0.37, 0.37, MID - 0.315, MID - 0.3, 0.22, 0.245, 0.002)
    lean = (-0.08, 0.1, 0.02)[k % 3]
    b.limb(mat("#4a3440", 0.85), [(0, MID, 0.25), (lean, MID, 0.85), (lean * 0.4, MID, 1.45)], [0.085, 0.065, 0.05], 10, 5)
    for side in (-1, 1):
        b.limb(mat("#4a3440", 0.85), [(lean * 0.7, MID, 1.1), (side * 0.3, MID + 0.05, 1.6)], [0.045, 0.02], 8, 2)
    blossom(b, lean, MID, 1.85, ("#c03a7c", "#e0569a", "#f58abd", "#ffc2de"), ("cerisier", k), 1.05)


def planter(b, k):
    b.cylinder(mat("#4a5068", 0.5, 0.3), 0, MID, 0, 0.5, 0.26, 0.34, 26)
    b.cylinder(mat("#2fe6ff", glow=5), 0, MID, 0.4, 0.425, 0.335, sides=26)
    r = rng("fougere", k)
    for q in range(22):
        a, h = math.tau * q / 22, r.uniform(0.5, 1.0)
        c, s = math.cos(a), math.sin(a)
        b.limb(mat(r.choice(["#2f8f5a", "#3fb06a", "#267a52"]), 0.7), [(c * 0.05, MID + s * 0.05, 0.48), (c * 0.24, MID + s * 0.24, 0.5 + h * 0.8), (c * 0.5, MID + s * 0.5, 0.45 + h * 0.5)], [0.035, 0.06, 0.006], 8, 5, 0.25)


def pillar(b, k, shaft="#b9a67c", band="#2f6a5a", cap="#8a7a5a", high=2.3, glow_=None):
    b.box(mat(cap, 0.7), -0.34, 0.34, MID - 0.34, MID + 0.34, 0, 0.16, 0.03)
    b.box(mat(shaft, 0.5), -0.27, 0.27, MID - 0.27, MID + 0.27, 0.14, high, 0.04)
    b.box(mat(band, 0.4), -0.28, 0.28, MID - 0.28, MID + 0.28, high * 0.42, high * 0.56, 0.02)
    if glow_:
        b.box(mat(glow_, glow=6), -0.285, 0.285, MID - 0.285, MID - 0.27, high * 0.485, high * 0.505, 0.002)
    b.box(mat(cap, 0.7), -0.36, 0.36, MID - 0.36, MID + 0.36, high - 0.02, high + 0.16, 0.03)


def tank(b, k):
    for x, h in ((-0.17, 1.3), (0.19, 1.1)):
        b.cylinder(mat("#d8efe9", 0.4, 0.1, coat=0.4), x, MID, 0.05, h, 0.15, sides=22)
        b.sphere(mat("#2f9c95", 0.4), x, MID, h, 1, 12, 18, (0.15, 0.15, 0.13))
        b.cylinder(m(GOLD), x, MID, h + 0.1, h + 0.22, 0.04, sides=12)
    b.box(m(STEEL), -0.38, 0.38, MID - 0.2, MID + 0.2, 0, 0.07, 0.02)


def candelabra(b, k):
    b.cylinder(mat("#3a3358", 0.5), 0, MID, 0, 0.12, 0.34, 0.3, 24)
    b.cylinder(m(GOLD), 0, MID, 0.12, 1.25, 0.045, sides=12)
    for x, z in ((-0.34, 1.35), (-0.17, 1.45), (0, 1.55), (0.17, 1.45), (0.34, 1.35)):
        b.limb(m(GOLD), [(0, MID, 1.1), (x, MID, 1.16), (x, MID, z)], [0.026] * 3, 8, 4)
        b.cylinder(mat("#f6e9cf", 0.5, sss=0.3), x, MID, z, z + 0.2, 0.042, sides=12)
        b.limb(mat("#ffc457", glow=9), [(x, MID, z + 0.2), (x + 0.01, MID, z + 0.28), (x, MID, z + 0.4)], [0.02, 0.032, 0.003], 10, 5)


def rack(b, k):
    b.box(mat("#1c1a2a", 0.45, 0.4), -0.34, 0.34, MID - 0.3, MID + 0.32, 0, 2.1, 0.04)
    r = rng("rack", k)
    for q in range(11):
        z = 0.16 + q * 0.17
        b.box(mat("#2c2940", 0.4, 0.4), -0.29, 0.29, MID - 0.315, MID - 0.295, z, z + 0.13, 0.01)
        for c in range(4):
            if r.random() < 0.7:
                b.box(mat(r.choice(["#8a5cff", "#2fe6ff", "#ff8ad0"]), glow=8), -0.23 + c * 0.13, -0.17 + c * 0.13, MID - 0.322, MID - 0.314, z + 0.05, z + 0.075, 0.002)


def topiary(b, k):
    b.box(m(WHITE), -0.34, 0.34, MID - 0.3, MID + 0.3, 0, 0.46, 0.04)
    b.box(m(GOLD), -0.35, 0.35, MID - 0.31, MID + 0.31, 0.34, 0.4, 0.01)
    greens = ("#1f5a3c", "#2f7a4c", "#4a9a5c", "#7fc07a")
    if k % 2:
        b.limb(mat("#5a4434", 0.8), [(0, MID, 0.4), (0, MID, 1.1)], [0.04, 0.04], 8, 1)
        blossom(b, 0, MID, 1.35, greens, ("boule", k), 0.72, 6, 0.06)
    else:
        for q in range(4):
            blossom(b, 0, MID, 0.72 + q * 0.34, greens, ("cone", k, q), 0.72 - q * 0.15, 5, 0.06)


def column(b, k):
    b.cylinder(m(WHITE), 0, MID, 0, 0.14, 0.38, 0.34, 30)
    b.cylinder(m(WHITE), 0, MID, 0.14, 2.5, 0.25, 0.22, 30)
    for z in (0.14, 2.3):
        b.cylinder(m(GOLD), 0, MID, z, z + 0.07, 0.28, sides=30)
    b.cylinder(mat("#ffcf6e", glow=6), 0, MID, 2.37, 2.395, 0.26, sides=30)
    b.cylinder(m(WHITE), 0, MID, 2.48, 2.64, 0.28, 0.38, 30)


def pine(b, k):
    b.limb(mat("#6a4a34", 0.9), [(0, MID, 0), (0.05, MID, 0.8), (-0.04 + 0.06 * k, MID, 1.5)], [0.11, 0.08, 0.06], 10, 5)
    blossom(b, 0.02, MID, 1.6, ("#1f6a3a", "#2f8a48", "#56ad54", "#9fd06a"), ("pin", k), 1.2, 9, 0.1)


def palm(b, k):
    b.limb(mat("#8a6a48", 0.9), [(0, MID, 0), (0.1, MID, 0.9), (0.02, MID, 1.9)], [0.11, 0.075, 0.07], 10, 6)
    for q in range(11):
        a = math.tau * q / 11 + 0.2
        c, s = math.cos(a), math.sin(a)
        b.limb(mat(("#3f9a4a", "#5ab854", "#2f8042")[q % 3], 0.7), [(0.02, MID, 1.9), (0.02 + c * 0.4, MID + s * 0.4, 2.2), (0.02 + c * 0.85, MID + s * 0.85, 1.85)], [0.04, 0.11, 0.008], 8, 7, 0.18, (-s, c, 0))
    for q in range(3):
        b.sphere(mat("#6a4a2a", 0.8), 0.02 + 0.09 * math.cos(q * 2.1), MID - 0.05 + 0.09 * math.sin(q * 2.1), 1.82, 0.075, 10, 14)


def rock(b, k):
    r = rng("rocher", k)
    for x, y, s in ((-0.05, MID, 0.4), (0.32, MID - 0.2, 0.24), (-0.4, MID - 0.25, 0.18)):
        b.sphere(mat("#a39a8c", 0.9), x, y, s * 0.45, s, 18, 26, (1, 0.85, r.uniform(0.7, 0.95)))


TREES = {
    "quai": [crates, barrels, bollard, crates], "neons": [cherry, cherry, planter, cherry],
    "metro": [pillar, lambda b, k: pillar(b, k, "#a89a78", "#8a3a34")], "hopital": [planter, tank, lambda b, k: pillar(b, k, "#e6efec", "#2f9c95", "#b9d0ca", 2.2, "#8ffae0")],
    "nef": [candelabra, rack, lambda b, k: pillar(b, k, "#4a4268", "#2e2848", "#5a5180", 2.5, "#8a5cff")], "tour": [column, topiary, column, topiary], "souvenir": [pine, palm, pine, rock],
}


def trees(map_id):
    strip(TREES[map_id], 2, 3, foot=0.1)
    save("maps/%s_trees" % map_id)
