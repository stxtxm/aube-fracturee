"""Icônes des objets : figurines vues de trois quarts, rendues en une planche que finish.py découpe.

Repère d'une icône : centrée en (0, 0, 0), face à −y, dans une boîte de 2 × 2.
"""
import math

import bpy
from kit import Builder, Vector, add, mat, move, reset, save, turn
from props import DARK, GOLD, STEEL, WHITE, m, prop_light, ring


def kit_box(body, cross):
    def draw(b):
        with b.within(turn("Z", -26)):
            b.box(mat(body, 0.35, coat=0.6), -0.74, 0.74, -0.28, 0.28, -0.62, 0.36, 0.13)
            b.box(m(DARK), -0.755, 0.755, -0.295, 0.295, -0.04, 0.02, 0.02)
            b.limb(m(STEEL), [(-0.28, 0, 0.34), (-0.24, 0, 0.62), (0.24, 0, 0.62), (0.28, 0, 0.34)], [0.055] * 4, 12, 6)
            b.box(mat(cross, glow=3.5), -0.1, 0.1, -0.32, -0.27, -0.5, 0.2, 0.02)
            b.box(mat(cross, glow=3.5), -0.35, 0.35, -0.32, -0.27, -0.25, -0.05, 0.02)
    return draw


def antivirus(b):
    with b.within(turn("Y", 42), turn("Z", 10)):
        b.limb(mat("#f4f2ff", 0.2, coat=0.8), [(0, 0, 0.0), (0, 0, 0.45)], [0.34, 0.34], 24, 1)
        b.limb(mat("#a04dff", 0.2, coat=0.8, glow=0.7), [(0, 0, -0.45), (0, 0, 0.0)], [0.34, 0.34], 24, 1)
        b.cylinder(mat("#ffffff", glow=5), 0, 0, -0.03, 0.03, 0.352, sides=32)


def cellule(b):
    with b.within(turn("Y", -18), turn("X", 10)):
        b.cylinder(mat("#232838", 0.35, 0.5), 0, 0, -0.78, 0.6, 0.42, sides=36)
        b.cylinder(m(STEEL), 0, 0, 0.6, 0.68, 0.38, 0.34, sides=36)
        b.cylinder(m(STEEL), 0, 0, 0.68, 0.82, 0.14, sides=24)
        b.cylinder(mat("#2fe6ff", glow=3.5), 0, 0, -0.5, 0.3, 0.428, sides=36)
        for z in (-0.3, -0.05, 0.2):
            b.cylinder(mat("#232838", 0.35, 0.5), 0, 0, z, z + 0.05, 0.436, sides=36)


def cafe(b):
    b.cylinder(mat("#f4efe6", 0.6), 0, 0, -0.8, 0.5, 0.36, 0.5, 40)
    b.cylinder(mat("#8a5a36", 0.85), 0, 0, -0.45, 0.2, 0.405, 0.473, 40)
    b.cylinder(mat("#2a2230", 0.4), 0, 0, 0.5, 0.6, 0.55, 0.53, 40)
    b.cylinder(mat("#2a2230", 0.4), 0, 0, 0.6, 0.72, 0.46, 0.42, 40)
    b.box(mat("#ffc457", glow=3), -0.14, 0.14, -0.47, -0.4, -0.2, 0.0, 0.05)


def gun(body, light, length, drum=0.0, barrel=0.07, stock=False, fins=0):
    """Arme tournée vers la droite ; `length` : longueur du canon."""
    def draw(b):
        shell, glow = mat(body, 0.3, 0.1, coat=0.6), mat(light, glow=6)
        back = -0.45 if not stock else -0.35
        with b.within(turn("Y", -20), turn("Z", 16), move(-(length - 0.35) / 2, 0, 0.1)):
            b.box(shell, back, 0.35, -0.13, 0.13, -0.12, 0.26, 0.07)
            b.box(m(DARK), 0.3, 0.3 + length, -barrel, barrel, 0.02, 0.02 + barrel * 2.2, 0.03)
            b.box(glow, back + 0.1, 0.3, -0.145, -0.125, 0.08, 0.14, 0.01)
            b.box(glow, 0.3, 0.26 + length, -barrel - 0.012, -barrel + 0.01, 0.06, 0.1, 0.005)
            b.cylinder(m(DARK), 0, 0, 0, 0.01, 0.01)
            with b.within(move(-0.18, 0, -0.1), turn("Y", 18)):
                b.box(m(DARK), -0.13, 0.11, -0.09, 0.09, -0.52, 0.06, 0.05)
            b.limb(m(STEEL), [(0.0, 0, -0.1), (0.05, 0, -0.27), (0.2, 0, -0.25), (0.22, 0, -0.1)], [0.025] * 4, 8, 5)
            with b.within(move(0.3 + length, 0, 0.02 + barrel * 1.1), turn("Y", 90)):
                b.cylinder(m(STEEL), 0, 0, -0.02, 0.1, barrel * 1.5, barrel * 1.3, 24)
                b.cylinder(glow, 0, 0, 0.1, 0.11, barrel * 0.9, sides=20)
            if drum:
                with b.within(move(0.05, 0, 0.2), turn("X", 90)):
                    b.cylinder(mat(light, 0.15, glow=2.5), 0, 0.1, -0.17, 0.17, drum, sides=30)
                    ring(b, m(STEEL), (0, 0.1, 0.17), drum, 0.04, "z", 30)
                    ring(b, m(STEEL), (0, 0.1, -0.17), drum, 0.04, "z", 30)
            for k in range(fins):
                x = 0.42 + k * (length - 0.2) / max(fins, 1)
                b.box(shell, x, x + 0.07, -barrel - 0.05, barrel + 0.05, -0.05, 0.08 + barrel * 2.2, 0.02)
            if stock:
                b.box(shell, -0.82, back, -0.1, 0.1, -0.02, 0.2, 0.05)
                b.box(shell, -0.9, -0.74, -0.11, 0.11, -0.3, 0.22, 0.05)
    return draw


def torso(cloth, trim, sleeves=True, long=False, plates="", glow=""):
    def draw(b):
        fabric, edge = mat(*cloth), mat(*trim)
        low = -0.86 if long else -0.62
        with b.within(turn("Z", -18), move(0, 0, -0.02)):
            b.loft(fabric, [(0, 0, low, 0.56 if long else 0.44, 0.33), (0, 0, -0.2, 0.42, 0.27), (0, 0, 0.3, 0.5, 0.29), (0, 0, 0.56, 0.36, 0.22), (0, 0, 0.66, 0.2, 0.17)], 36, 6, (0.015, 0.985))
            ring(b, edge, (0, 0, 0.66), 0.21, 0.07, "z", 28, flat=0.85)
            b.limb(edge, [(-0.015, -0.34, low), (-0.015, -0.29, -0.2), (-0.015, -0.31, 0.3), (-0.015, -0.22, 0.6)], [0.03] * 4, 8, 6)
            if sleeves:
                for s in (-1, 1):
                    b.limb(fabric, [(s * 0.4, 0, 0.42), (s * 0.66, -0.02, 0.1), (s * 0.7, -0.14, -0.36)], [0.19, 0.16, 0.14], 18, 6)
                    b.limb(edge, [(s * 0.7, -0.14, -0.38), (s * 0.7, -0.15, -0.44)], [0.15, 0.15], 18, 1)
            if plates:
                armor = mat(plates, 0.3, 0.6, coat=0.5)
                for s in (-1, 1):
                    b.box(armor, min(s * 0.05, s * 0.36), max(s * 0.05, s * 0.36), -0.4, -0.25, -0.02, 0.36, 0.05)
                    b.box(armor, min(s * 0.05, s * 0.34), max(s * 0.05, s * 0.34), -0.38, -0.23, -0.4, -0.08, 0.05)
                    b.sphere(armor, s * 0.46, 0, 0.45, 0.19, 10, 16, (1, 1, 0.8))
            if glow:
                b.sphere(mat(glow, glow=5), 0, -0.36, 0.1, 0.1, 10, 16, (1, 0.5, 1))
                for s in (-1, 1):
                    b.box(mat(glow, glow=5), min(s * 0.1, s * 0.3), max(s * 0.1, s * 0.3), -0.415, -0.39, 0.14, 0.18, 0.006)
    return draw


def bracelet(b):
    with b.within(turn("X", 62), turn("Z", 20)):
        ring(b, mat("#2b3147", 0.4, 0.5), (0, 0, 0), 0.62, 0.15, "z", 48)
        ring(b, mat("#35f0a0", glow=4), (0, 0, 0.1), 0.66, 0.035, "z", 48)
    with b.within(move(0, -0.5, 0.0), turn("X", -8)):
        b.box(mat("#1a2030", 0.3), -0.3, 0.3, -0.12, 0.1, -0.28, 0.24, 0.08)
        b.limb(mat("#35f0a0", glow=5), [(-0.22, -0.13, -0.02), (-0.08, -0.13, -0.02), (-0.02, -0.13, 0.14), (0.06, -0.13, -0.16), (0.11, -0.13, -0.02), (0.22, -0.13, -0.02)], [0.02] * 6, 6, 1)


def montre(b):
    strap, case = mat("#6a4130", 0.7), m(GOLD)
    with b.within(turn("Y", 14), turn("Z", -14)):
        for s in (-1, 1):
            b.limb(strap, [(0, 0.06, s * 0.36), (0, 0.1, s * 0.7), (0, 0.26, s * 0.92)], [0.21, 0.19, 0.17], 16, 5, 0.3, (1, 0, 0))
        with b.within(turn("X", 90)):
            b.cylinder(case, 0, 0, -0.08, 0.13, 0.5, 0.47, 44)
            b.cylinder(mat("#fff6dd", 0.3, glow=0.6), 0, 0, 0.13, 0.14, 0.41, sides=40)
        b.box(m(DARK), -0.022, 0.022, -0.165, -0.145, 0, 0.3, 0.005)
        b.box(mat("#ff8a3c", glow=2), 0, 0.22, -0.165, -0.145, -0.02, 0.02, 0.005)
        b.cylinder(case, 0.55, 0, -0.06, 0.06, 0.05, sides=12)


def keyring(b):
    ring(b, m(STEEL), (0, 0, 0.52), 0.28, 0.045, "y", 40)
    b.limb(m(STEEL), [(0, 0, 0.24), (0, 0, 0.12)], [0.035, 0.035], 8, 1)
    star = []
    for k in range(10):
        a, r = math.pi / 2 + math.tau * k / 10, (0.58, 0.28)[k % 2]
        star.append((math.cos(a) * r, math.sin(a) * r - 0.38))
    front, back = [(x, -0.12, z) for x, z in star], [(x, 0.06, z) for x, z in star]
    shape = mat("#ff7ab8", 0.35, coat=0.7)
    b._push(shape, front + back, [tuple(range(10)), tuple(range(10, 20))] + [(k, (k + 1) % 10, 10 + (k + 1) % 10, 10 + k) for k in range(10)])
    for x in (-0.1, 0.1):
        b.sphere(m(DARK), x, -0.13, -0.33, 0.04, 8, 10)
    b.limb(m(DARK), [(-0.07, -0.13, -0.46), (0, -0.13, -0.5), (0.07, -0.13, -0.46)], [0.014] * 3, 6, 5)


def radio(b):
    with b.within(turn("Z", -22)):
        b.box(mat("#c9482f", 0.45, coat=0.4), -0.72, 0.72, -0.2, 0.2, -0.56, 0.34, 0.1)
        b.box(mat("#f0dcb8", 0.6), -0.62, 0.62, -0.225, -0.19, -0.46, 0.24, 0.05)
        ring(b, m(STEEL), (-0.28, -0.235, -0.12), 0.25, 0.03, "y", 32)
        with b.within(move(-0.28, -0.225, -0.12), turn("X", 90)):
            b.cylinder(m(DARK), 0, 0, 0, 0.015, 0.24, sides=32)
        b.box(mat("#ffc457", glow=3), 0.08, 0.54, -0.24, -0.22, 0.02, 0.16, 0.01)
        for x in (0.18, 0.42):
            with b.within(move(x, -0.22, -0.22), turn("X", 90)):
                b.cylinder(m(GOLD), 0, 0, 0, 0.06, 0.09, sides=20)
        b.limb(m(STEEL), [(0.5, 0.05, 0.32), (0.78, 0.05, 0.92)], [0.025, 0.018], 8, 1)
        b.limb(mat("#c9482f", 0.45), [(-0.5, 0, 0.32), (-0.45, 0, 0.55), (0.25, 0, 0.55), (0.3, 0, 0.32)], [0.045] * 4, 10, 6)


def key_of_light(b):
    gold = mat("#ffb02a", 0.22, 0.7, glow=0.5)
    with b.within(turn("Y", 38)):
        ring(b, gold, (0, 0, 0.45), 0.34, 0.085, "y", 44)
        for k in range(8):
            a = math.tau * k / 8
            b.limb(gold, [(math.cos(a) * 0.42, 0, 0.45 + math.sin(a) * 0.42), (math.cos(a) * 0.54, 0, 0.45 + math.sin(a) * 0.54)], [0.045, 0.02], 8, 1)
        b.sphere(mat("#fff3cc", glow=9), 0, 0, 0.45, 0.17, 14, 20)
        b.limb(gold, [(0, 0, 0.1), (0, 0, -0.92)], [0.075, 0.075], 14, 1)
        for z, w in ((-0.84, 0.36), (-0.6, 0.27)):
            b.box(gold, 0.0, w, -0.06, 0.06, z - 0.06, z + 0.06, 0.02)


def phone(b):
    with b.within(turn("Z", -20), turn("X", -8)):
        b.box(mat("#222838", 0.35, 0.3, coat=0.6), -0.46, 0.46, -0.08, 0.08, -0.84, 0.84, 0.1)
        b.box(mat("#ffb84a", 0.3, glow=1.6), -0.4, 0.4, -0.1, -0.07, -0.72, 0.72, 0.04)
        for k, h in enumerate((0.14, 0.3, 0.5, 0.24, 0.42, 0.18)):
            x = -0.27 + k * 0.108
            b.box(mat("#ffffff", glow=5), x - 0.026, x + 0.026, -0.115, -0.1, -h / 2, h / 2, 0.01)


def card(front, band, mark):
    def draw(b):
        with b.within(turn("Z", -20), turn("Y", -12), turn("X", -6)):
            b.box(mat(front, 0.35, coat=0.7), -0.82, 0.82, -0.045, 0.045, -0.54, 0.54, 0.06)
            b.box(mat(band, glow=2.2), -0.825, 0.825, -0.055, -0.03, 0.18, 0.32, 0.01)
            if mark == "croix":
                b.box(mat("#35e08a", glow=2.2), -0.56, -0.44, -0.06, -0.03, -0.38, 0.02, 0.01)
                b.box(mat("#35e08a", glow=2.2), -0.7, -0.3, -0.06, -0.03, -0.24, -0.12, 0.01)
            else:
                ring(b, mat("#ffffff", glow=3), (-0.5, -0.055, -0.18), 0.17, 0.035, "y", 32)
            for z, w in ((-0.08, 0.6), (-0.24, 0.44)):
                b.box(mat("#dfe6ff", 0.5) if mark != "croix" else m(DARK), -0.1, -0.1 + w, -0.055, -0.04, z - 0.04, z + 0.04, 0.01)
            ring(b, m(STEEL), (0, 0, 0.62), 0.09, 0.03, "y", 20)
    return draw


def cassette(b):
    with b.within(turn("Z", -18), turn("X", -10)):
        b.box(mat("#2c3350", 0.4, coat=0.4), -0.84, 0.84, -0.1, 0.1, -0.54, 0.54, 0.07)
        b.box(mat("#f6e7c8", 0.7), -0.72, 0.72, -0.12, -0.09, -0.2, 0.44, 0.03)
        b.box(mat("#ff8a3c", 0.5, glow=0.8), -0.72, 0.72, -0.125, -0.1, 0.28, 0.36, 0.01)
        b.box(m(DARK), -0.46, 0.46, -0.13, -0.1, -0.12, 0.16, 0.05)
        for x in (-0.28, 0.28):
            ring(b, m(WHITE), (x, -0.135, 0.02), 0.1, 0.028, "y", 24)
            for k in range(3):
                a = math.tau * k / 3
                b.limb(m(WHITE), [(x + math.cos(a) * 0.09, -0.135, 0.02 + math.sin(a) * 0.09), (x + math.cos(a) * 0.04, -0.135, 0.02 + math.sin(a) * 0.04)], [0.018, 0.018], 6, 1)
        b.box(mat("#3d4668", 0.4), -0.42, 0.42, -0.13, -0.08, -0.54, -0.34, 0.02)


def moon(b):
    """Croissant : des ellipses dont le creux est repoussé vers la droite."""
    glow = mat("#ffe39a", 0.4, glow=2.6)
    with b.within(turn("Y", -24)):
        points, widths = [], []
        for k in range(17):
            a = math.radians(62 + 236 * k / 16)
            points.append((math.cos(a) * 0.5 + 0.12, 0, math.sin(a) * 0.5 + 0.04))
            widths.append(0.03 + 0.27 * math.sin(math.pi * k / 16) ** 1.2)
        b.limb(glow, points, widths, 20, 2)
    b.cylinder(mat("#4a3a66", 0.5), 0.02, 0, -0.94, -0.8, 0.44, 0.38, 36)
    for x, z, r in ((0.5, 0.5, 0.07), (0.66, 0.16, 0.05)):
        b.sphere(mat("#ffffff", glow=6), x, -0.05, z, r, 8, 12)


def fuse_(b):
    with b.within(turn("Y", 56), turn("X", 8)):
        b.cylinder(mat("#2fe6ff", 0.1, glow=1.5), 0, 0, -0.5, 0.5, 0.25, sides=32)
        b.limb(mat("#ffffff", glow=8), [(0, -0.2, -0.5), (0.05, -0.24, -0.16), (-0.05, -0.24, 0.16), (0, -0.2, 0.5)], [0.03] * 4, 8, 6)
        for s in (-1, 1):
            b.cylinder(m(STEEL), 0, 0, min(s * 0.46, s * 0.84), max(s * 0.46, s * 0.84), 0.32, sides=32)
            b.cylinder(m(GOLD), 0, 0, min(s * 0.52, s * 0.6), max(s * 0.52, s * 0.6), 0.335, sides=32)


def bell(b):
    gold = mat("#f2b93a", 0.22, 0.9)
    b.sphere(gold, 0, 0, -0.14, 0.6, 20, 32)
    ring(b, gold, (0, 0, -0.14), 0.605, 0.05, "z", 48)
    b.box(mat("#2a1a08", 0.9), -0.34, 0.34, -0.66, -0.3, -0.5, -0.43, 0.03)
    for x in (-0.34, 0.34):
        b.sphere(mat("#2a1a08", 0.9), x, -0.38, -0.46, 0.09, 10, 14)
    ring(b, gold, (0, 0, 0.6), 0.16, 0.05, "y", 28)
    b.limb(mat("#e0455e", 0.6), [(-0.55, 0.05, 0.86), (-0.12, 0, 0.62), (0.12, 0, 0.62), (0.55, 0.05, 0.86)], [0.09, 0.05, 0.05, 0.09], 12, 6, 0.4, (0, 1, 0))


def coin(b):
    with b.within(turn("Z", -24), turn("X", 90)):
        b.cylinder(mat("#f0a92e", 0.25, 0.9), 0, 0, -0.1, 0.1, 0.8, sides=56)
        ring(b, mat("#ffd977", 0.22, 0.9), (0, 0, 0.1), 0.72, 0.07, "z", 56)
        b.cylinder(mat("#ffe6a0", 0.3, 0.6, glow=0.8), 0, 0, 0.08, 0.15, 0.26, sides=32)
        for k in range(8):
            a = math.tau * k / 8
            b.limb(mat("#ffe6a0", 0.3, 0.6, glow=0.8), [(math.cos(a) * 0.37, math.sin(a) * 0.37, 0.11), (math.cos(a) * 0.52, math.sin(a) * 0.52, 0.11)], [0.045, 0.03], 8, 1)


ICONS = {
    "injecteur": kit_box("#f3f5f8", "#2fdc86"), "injecteur_plus": kit_box("#ff9d3c", "#ffffff"), "ampoule": kit_box("#7b5cff", "#ffe9a8"),
    "antivirus": antivirus, "cellule": cellule, "cafe": cafe,
    "decoupeur": gun("#e8862c", "#ff9a3c", 0.42, 0, 0.1), "pistolet": gun("#eef2f8", "#2de2ff", 0.55), "carabine": gun("#3a2f5c", "#ff4fd0", 0.85, 0, 0.065, True),
    "arc": gun("#2c3350", "#a878ff", 0.7, 0.24, 0.12, True, 3), "lance": gun("#f3ead6", "#ffd873", 0.8, 0.2, 0.15, True, 2),
    "veste": torso(("#e39a34", 0.7), ("#20242f", 0.6)), "gilet": torso(("#2a3144", 0.7), ("#ff8a3c", 0.5), False, False, "#5b6a8c"),
    "manteau": torso(("#c9d3e6", 0.16, 0.95), ("#7fe3ff", 0.3, 0.2), True, True), "exo": torso(("#262b3a", 0.5, 0.4), ("#9aa5bf", 0.3, 0.9), True, False, "#aab4cb", "#2fe6ff"),
    "bracelet": bracelet, "porte_cles": keyring, "radio": radio, "montre": montre, "grelot": bell,
    "cle": key_of_light, "message": phone, "passe": card("#5a3bd8", "#2fe6ff", "rond"), "badge": card("#f4f6fa", "#2fb8ff", "croix"),
    "cassette": cassette, "veilleuse": moon, "fusible": fuse_, "coin": coin,
}
COLUMNS = 7


STEP = 3.0  # écart entre deux objets : le plus long (fusil à plasma) tient dans sa case


def sheet(_name="tout"):
    """Toutes les icônes en une planche, dans l'ordre de ICONS."""
    reset(64, "#9fb0e0", 0.7, exposure=0.35, glow=0.45)
    prop_light()
    rows, tilt = math.ceil(len(ICONS) / COLUMNS), math.radians(20)
    look, up = Vector((0, math.cos(tilt), -math.sin(tilt))), Vector((0, math.sin(tilt), math.cos(tilt)))
    b = Builder()
    for k, draw in enumerate(ICONS.values()):
        at = Vector(((k % COLUMNS) * STEP, 0, 0)) - up * (k // COLUMNS) * STEP
        with b.within(move(*at)):
            draw(b)
    b.build()
    camera = bpy.data.cameras.new("camera")
    camera.type, camera.sensor_fit, camera.ortho_scale, camera.clip_end = "ORTHO", "HORIZONTAL", COLUMNS * STEP, 500
    middle = (Vector((COLUMNS - 1, 0, 0)) - up * (rows - 1)) * STEP / 2
    scene = bpy.context.scene
    scene.camera = add(camera, "camera", middle - look * 100, (math.pi / 2 - tilt, 0, 0))
    scene.render.resolution_x, scene.render.resolution_y = COLUMNS * 240, rows * 240
    save("icons")
