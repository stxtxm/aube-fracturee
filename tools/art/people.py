"""Personnages : des figurines articulées, décrites par quelques réglages (CAST) et posées par script.

Repère d'un personnage : il regarde vers −y, x vers la droite de l'image, z vers le haut, pieds en z = 0.
Une unité = une case de la carte ; un adulte mesure environ 1,4.
"""
import math

import bpy
from kit import Builder, Matrix, Nodes, Vector, add, aim, light, mat, move, reset, rng, save, turn

REST = {"yaw": 0, "lean": 0, "twist": 0, "lift": 0, "legs": (0, 0, 0, 0), "arms": (4, 14, 4, 14), "out": (10, 10),
        "head": (0, 0, 0), "eyes": "open", "mood": "calme", "sway": 0, "feet": 0}
HEAD = 0.2


def skin(color):
    return mat(color, 0.48, sss=0.25, sheen=0.15)


def cloth(color, rough=0.82):
    return mat(color, rough, sheen=0.35)


def leather(color):
    return mat(color, 0.38, coat=0.35)


# --- Tête ----------------------------------------------------------------------

def head_point(yaw, pitch, lift=1.0):
    """Point de la tête dans la direction donnée (degrés ; yaw 0 = devant)."""
    a, p = math.radians(yaw), math.radians(pitch)
    x, y, z = math.sin(a) * math.cos(p), -math.cos(a) * math.cos(p), math.sin(p)
    if z < 0:
        k = (-z) ** 1.25
        x *= 1 - 0.30 * k
        y *= 1 - (0.06 if y < 0 else 0.34) * k
    if y > 0:
        y *= 1.07
    return Vector((x * 0.92, y * 0.97, z * 1.04)) * HEAD * lift


def on_face(yaw, pitch, lift=1.0):
    """Repère posé sur le visage : −y sort de la peau."""
    at, step = head_point(yaw, pitch, lift), 3
    side = (head_point(yaw + step, pitch) - head_point(yaw - step, pitch)).normalized()
    up = (head_point(yaw, pitch + step) - head_point(yaw, pitch - step)).normalized()
    out = side.cross(up).normalized()
    return Matrix.Translation(at) @ Matrix((side, -out, out.cross(side))).transposed().to_4x4()


def skull(b, material, lift=1.0, floor=None, sides=40, rings=26):
    """Tête entière, ou calotte au-dessus de floor(yaw) (cheveux, bonnet, capuche)."""
    verts, faces = [], []
    for j in range(rings + 1):
        for k in range(sides):
            yaw = 360 * k / sides - 180
            low = -90 if floor is None else floor(yaw)
            pitch = 90 - (90 - low) * j / rings
            grow = lift(yaw, pitch) if callable(lift) else lift
            verts.append(tuple(head_point(yaw, pitch, grow)))
    for j in range(rings):
        for k in range(sides):
            a, c = j * sides + k, j * sides + (k + 1) % sides
            faces.append((a, c, c + sides, a + sides))
    b._push(material, verts, faces, True)


def face(b, s, p):
    tone = skin(s["skin"])
    skull(b, tone)
    for side in (-1, 1):
        with b.within(on_face(side * 92, -6, 0.98)):
            b.sphere(tone, 0, 0, 0, 0.042, 8, 12, (0.55, 0.45, 1))
    with b.within(on_face(0, -14, 1.0)):
        b.sphere(tone, 0, 0, 0, s.get("nose", 0.024), 8, 12, (0.85, 0.9, 0.95))
    if "glare" in s:
        for side in (-1, 1):
            with b.within(on_face(side * 22, -4, 1.0)):
                b.sphere(mat(s["glare"], glow=14), 0, -0.004, 0, 1, 10, 16, (0.026, 0.012, 0.03 if p["eyes"] != "shut" else 0.005))
        return
    mood, lids = p["mood"], p["eyes"]
    line = mat(s.get("lash", "#1a1118"), 0.5)
    brow = mat(s.get("brow", s.get("hair", ("", "#1d1a24"))[1]), 0.7)
    inner = {"inquiet": 9, "content": 3, "dur": -7}.get(mood, 0)
    outer = {"inquiet": -5, "content": 0, "dur": 5}.get(mood, 0)
    for side in (-1, 1):
        closed = lids == "shut" or (mood == "content" and lids != "wide")
        if closed:
            bow = 5 if mood == "content" else -4
            points = [head_point(side * y, -4 + bow * (1 - ((y - 24) / 11) ** 2), 1.008) for y in (13, 18, 24, 30, 35)]
            b.limb(line, points, [0.005, 0.008, 0.009, 0.008, 0.005], 8, 3)
        else:
            lid_at = {"dur": -24, "inquiet": -58}.get(mood, s.get("lid", -42)) if lids != "wide" else -74
            with b.within(on_face(side * 24, -5, 0.97)):
                b.sphere(mat("#f1ebe6", 0.3, coat=0.5), 0, 0.005, 0, 1, 14, 20, (0.038, 0.019, 0.043))
                look = -side * 0.003 + p.get("gaze", 0) * 0.008
                b.sphere(mat(s.get("eyes", "#4a2f22"), 0.2, coat=1.0), look, -0.0035, -0.002, 1, 12, 18, (0.031, 0.0145, 0.0375))
                b.sphere(mat("#0a0708", 0.15, coat=1.0), look, -0.0115, -0.002, 1, 10, 16, (0.019, 0.0095, 0.025))
                b.sphere(mat("#ffffff", glow=2.2), look + 0.01, -0.0212, 0.011, 0.0058, 6, 8)
                # Paupière : elle donne le regard (posé, dur, inquiet, surpris).
                with b.within(turn("Y", side * {"inquiet": 15, "dur": -13}.get(mood, 3)), turn("X", lid_at)):
                    lid = [(0.0415 * math.cos(u) * math.cos(v), -0.0265 * math.cos(u) * math.sin(v), 0.046 * math.sin(u)) for u in (math.radians(a) for a in range(0, 91, 15)) for v in (math.radians(c) for c in range(0, 181, 15))]
                    b._push(mat(s["skin"], 0.95), lid, [(13 * j + k, 13 * j + k + 1, 13 * j + k + 14, 13 * j + k + 13) for j in range(6) for k in range(12)], True)
                    rim = [(0.0425 * math.cos(math.radians(c)), -0.0285 * math.sin(math.radians(c)), 0.0) for c in range(-6, 187, 16)]
                    b.limb(line, rim, [0.0035] + [0.0062] * (len(rim) - 2) + [0.0035], 8, 1)
        arch = 17
        points = [head_point(side * y, arch + h, 1.02) for y, h in ((8, inner), (20, 4 + inner * 0.35), (36, outer))]
        b.limb(brow, points, [0.008, 0.0125 * s.get("brows", 1), 0.005], 8, 5, 0.75)
    smile = {"content": 7, "inquiet": -4, "dur": -2.5}.get(mood, 1.5)
    wide = 15 if mood == "content" else 10
    lip = mat(s.get("lips", "#7a3a3a"), 0.5)
    points = [head_point(x, -33 + smile * (x / wide) ** 2, 1.006) for x in (-wide, -wide / 2, 0, wide / 2, wide)]
    b.limb(lip, points, [0.004, 0.0075, 0.0085, 0.0075, 0.004], 8, 4, 0.8)


# --- Cheveux et coiffes ----------------------------------------------------------

def lock(b, material, path, width, flat=0.55, tip=0.12):
    """Mèche : part large, finit en pointe. `path` : (yaw, pitch, éloignement de la tête)."""
    points = [head_point(*step) for step in path]
    n = len(points) - 1
    radii = [width * (0.75 + 0.5 * math.sin(math.pi * min(k / n * 1.15, 1)) if k < n else tip) for k in range(n + 1)]
    out = points[0].cross(points[-1])
    b.limb(material, points, radii, 10, 5, flat, out if out.length > 1e-4 else None)


def hair(b, s):
    style, color = s["hair"][0], s["hair"][1]
    main = mat(color, 0.42, coat=0.25, sheen=0.2)
    second = mat(s["hair"][2], 0.42, coat=0.25) if len(s["hair"]) > 2 else main
    r = rng("cheveux", s["id"])

    def line(front, side, back):
        def floor(yaw):
            a = abs(yaw)
            return front + (side - front) * min(a / 75, 1) ** 2 if a < 75 else side + (back - side) * ((a - 75) / 105)
        return floor

    def crown(floor, count, width, over, lift=1.1, spike=0.0, sweep=0, skip=lambda yaw: False, tone=lambda yaw: main):
        """Couronne de mèches, du sommet vers la racine des cheveux."""
        for k in range(count):
            yaw = 360 * k / count - 180 + r.uniform(-5, 5)
            if skip(yaw):
                continue
            end = floor(yaw) - over * r.uniform(0.75, 1.2)
            bend = sweep * r.uniform(0.7, 1.2)
            lock(b, tone(yaw), [(yaw - bend, 88, lift + 0.09), (yaw - bend * 0.6, 62, lift + 0.06), (yaw, (62 + end) / 2, lift + 0.03 + spike * 0.4), (yaw + bend * 0.5, end, lift + spike)], width * r.uniform(0.85, 1.15))

    if style == "court":
        floor = line(38, 4, -30)
        skull(b, main, lambda yaw, pitch: 1.03 + 0.05 * min((pitch - floor(yaw)) / 25, 1), floor)
        if "hat" not in s:
            crown(floor, 22, 0.05, 2, 1.06, 0.02, 30)
            for yaw in (-34, -16, 2, 20, 38):
                lock(b, main, [(yaw + 34, 80, 1.14), (yaw + 22, 56, 1.2), (yaw + 6, 40, 1.19), (yaw - 8, 33, 1.07)], 0.05)
    elif style == "fou":  # Kael : mèches en bataille, balayées d'un côté
        floor = line(30, 2, -28)
        skull(b, main, lambda yaw, pitch: 1.02 + 0.08 * min((pitch - floor(yaw)) / 25, 1), floor)
        crown(floor, 26, 0.05, 6, 1.1, 0.1, 16)
        for yaw, pitch, turnx in ((-38, 17, 20), (-20, 13, 22), (-4, 12, 24), (12, 15, 22), (28, 20, 18), (-50, 8, 10), (50, 10, -8)):
            lock(b, second if yaw in (-4, 12) else main, [(yaw - turnx * 1.2, 84, 1.2), (yaw - turnx * 0.7, 54, 1.23), (yaw, 32, 1.2), (yaw + turnx * 0.4, pitch, 1.1)], 0.052)
        for yaw, back in ((-30, 62), (10, 70), (60, 62), (-80, 60)):
            lock(b, main, [(yaw + 160, 60, 1.05), (yaw + 150, 76, 1.18), (yaw + 90, 84, 1.3), (yaw, back + 12, 1.36)], 0.045)
    elif style == "ras":
        floor = line(40, 6, -26)
        skull(b, mat(color, 0.9), lambda yaw, pitch: 1.0 + 0.022 * min((pitch - floor(yaw)) / 10, 1), floor)
    elif style in ("bob", "long", "carre"):
        floor = line(34, 2, -20)
        skull(b, main, lambda yaw, pitch: 1.03 + 0.07 * min((pitch - floor(yaw)) / 25, 1), floor)
        drop = {"bob": 0.24, "carre": 0.2, "long": 0.46}[style]
        for k in range(26):
            yaw = 360 * k / 26 - 180 + r.uniform(-3, 3)
            if abs(yaw) < 48:
                continue
            base = head_point(yaw, 0, 1.13)
            length = drop * (1 if abs(yaw) > 80 else 0.86) * r.uniform(0.94, 1.05)
            tuck = 0.86 if style != "long" else 0.95
            points = [head_point(yaw * 0.96, 88, 1.17), head_point(yaw, 45, 1.17), base, base * 1.02 - Vector((0, 0, length * 0.55)), Vector((base.x * tuck, base.y * tuck, -length))]
            b.limb(main if k % 5 else second, points, [0.03, 0.05, 0.055, 0.052, 0.022], 10, 5, 0.6, points[0].cross(points[2]))
        for yaw, pitch, turnx in ((-40, 4, 26), (-26, 12, 26), (-10, 17, 24), (8, 20, 20), (30, 15, -14), (44, 4, -10)):
            lock(b, second if style == "long" and yaw == -26 else main, [(yaw - turnx, 86, 1.18), (yaw - turnx * 0.6, 56, 1.2), (yaw, 36, 1.18), (yaw + turnx * 0.3, pitch, 1.09)], 0.05)
    elif style in ("queue", "chignon"):
        floor = line(36, 6, -24)
        skull(b, main, lambda yaw, pitch: 1.02 + 0.07 * min((pitch - floor(yaw)) / 25, 1), floor)
        for k in range(22):
            yaw = 360 * k / 22 - 180
            low, high = floor(yaw) + 2, max(floor(yaw) + 30, 30)
            lock(b, main if k % 4 else second, [(yaw, low, 1.05), (yaw, (low + high) / 2, 1.12), (yaw, high, 1.13), (yaw * 0.5 + (90 if yaw > 0 else -90), 62, 1.15), (180, 34, 1.14)], 0.046, 0.5, 0.5)
        if style == "chignon":
            with b.within(Matrix.Translation(head_point(180, 42, 1.36))):
                for k in range(7):
                    a = math.tau * k / 7
                    b.sphere(main, math.cos(a) * 0.035, 0.0, math.sin(a) * 0.035, 0.062, 10, 14)
        else:
            base = head_point(180, 34, 1.16)
            for dx in (-0.03, 0.0, 0.03):
                b.limb(main if dx else second, [base, base + Vector((dx, 0.1, 0.02)), base + Vector((dx * 1.6, 0.15, -0.16)), base + Vector((dx, 0.1, -0.36))], [0.04, 0.05, 0.045, 0.01], 10, 6, 0.8)
            b.sphere(mat(s.get("accent", "#ffb13b"), 0.4, glow=s.get("tie_glow", 0)), base.x, base.y + 0.02, base.z, 0.045, 8, 14)
        for side in (-1, 1):
            lock(b, main, [(side * 20, 60, 1.1), (side * 40, 38, 1.14), (side * 58, 8, 1.1), (side * 62, -22, 1.06)], 0.026)
    elif style == "boucle":
        floor = line(34, -2, -30)
        skull(b, main, 1.05, floor)
        for _ in range(s.get("curls", 130)):
            yaw, pitch = r.uniform(-180, 180), 90 - 120 * math.sqrt(r.random())
            if pitch < floor(yaw) or "hat" in s and pitch > 20 - max(abs(yaw) - 90, 0) * 0.3:  # rien ne perce la casquette
                continue
            at = head_point(yaw, pitch, r.uniform(1.1, 1.24))
            b.sphere(main if r.random() < 0.8 else second, *at, r.uniform(0.028, 0.045), 7, 10)
    elif style == "cote":  # Mira : rasé d'un côté, longue mèche de l'autre
        floor = line(36, 4, -26)
        skull(b, mat("#1c1622", 0.9), lambda yaw, pitch: 1.0 + 0.025 * min((pitch - floor(yaw)) / 10, 1), floor)
        for k in range(15):
            t = k / 14
            yaw = 178 - 176 * t
            end = -34 + 46 * max(0, (t - 0.55) / 0.45) + r.uniform(-4, 4)
            lock(b, main if k % 3 else second, [(-30 + t * 8, 58, 1.07), (yaw * 0.3, 84, 1.2), (yaw, 48, 1.25), (yaw - 6, 14, 1.2), (yaw - 10, end, 1.08)], 0.056)


def headwear(b, s, p):
    kind, *rest = s["hat"]
    color = rest[0] if rest else "#333333"
    cover = cloth(color)
    if kind == "bonnet":
        skull(b, cover, lambda yaw, pitch: 1.11 + 0.05 * math.sin(math.radians(max(pitch, 0))), lambda yaw: 26 if abs(yaw) < 90 else 4)
        ring = [(yaw, (28 if abs(yaw) < 90 else 28 - (abs(yaw) - 90) * 0.24)) for yaw in range(-180, 181, 15)]
        b.limb(cloth(rest[1] if len(rest) > 1 else color), [head_point(y, q, 1.13) for y, q in ring], [0.032] * len(ring), 10, 2, 1.3)
    elif kind == "casquette":
        skull(b, cover, lambda yaw, pitch: 1.1 + 0.04 * math.sin(math.radians(max(pitch, 0))), lambda yaw: 30 if abs(yaw) < 90 else 30 - (abs(yaw) - 90) * 0.3)
        brim = cloth(rest[1] if len(rest) > 1 else color)
        rows = []
        for u in range(9):
            a = math.radians(-62 + 124 * u / 8)
            inner = head_point(math.degrees(a), 30, 1.1)
            reach = 0.17 * math.cos(a * 0.9)
            rows.append((inner, inner + Vector((math.sin(a) * 0.04, -reach, -0.03 - reach * 0.12))))
        for thick in (0, -0.014):
            verts = [tuple(q + Vector((0, 0, thick))) for row in rows for q in row]
            b._push(brim, verts, [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(8)], True)
        edge = [row[1] + Vector((0, 0, -0.007)) for row in rows]
        b.limb(brim, edge, [0.009] * len(edge), 8, 2)
        b.sphere(mat(s.get("accent", "#ffffff"), 0.4, glow=s.get("badge_glow", 0)), *head_point(0, 44, 1.14), 0.022, 8, 12, (1, 0.5, 1))
    elif kind == "voile":
        skull(b, cover, lambda yaw, pitch: 1.07 + (0.06 if abs(yaw) > 60 else 0.03), lambda yaw: 34 - 0.0 * yaw if abs(yaw) < 30 else 34 - (abs(yaw) - 30) * 1.7 if abs(yaw) < 70 else -60)
        b.loft(cover, [(0, 0.0, -0.30, 0.19, 0.15), (0, 0.0, -0.24, 0.15, 0.13), (0, 0.01, -0.17, 0.135, 0.13), (0, 0.02, -0.1, 0.165, 0.16)], 24, 4, caps=False)
        trim = mat(rest[1] if len(rest) > 1 else color, 0.6)
        arc = [(-66, -34), (-64, -5), (-52, 22), (-30, 35), (0, 38), (30, 35), (52, 22), (64, -5), (66, -34)]
        b.limb(trim, [head_point(y, q, 1.1) for y, q in arc], [0.012] * len(arc), 8, 3)
    elif kind == "capuche":
        skull(b, cover, lambda yaw, pitch: 1.2 + (0.1 if abs(yaw) > 120 and pitch < 60 else 0), lambda yaw: 42 if abs(yaw) < 30 else 42 - (abs(yaw) - 30) * 2.0 if abs(yaw) < 75 else -48)
        arc = [(-74, -48), (-70, -12), (-54, 20), (-28, 42), (0, 47), (28, 42), (54, 20), (70, -12), (74, -48)]
        b.limb(cover, [head_point(y, q, 1.24) for y, q in arc], [0.024] * len(arc), 10, 3)
    elif kind == "casque":  # écouteurs
        shell = mat(color, 0.35, coat=0.5)
        arc = [(-90, 8), (-90, 40), (-90, 70), (90, 88), (90, 70), (90, 40), (90, 8)]
        b.limb(shell, [head_point(y, q, 1.24) for y, q in arc], [0.02] * 7, 10, 3, 0.8)
        for side in (-1, 1):
            with b.within(on_face(side * 92, -2, 1.14)):
                b.sphere(shell, 0, 0, 0, 1, 10, 18, (0.066, 0.04, 0.074))
                b.sphere(mat(s["accent"], glow=6), 0, -0.022, 0, 1, 8, 16, (0.038, 0.024, 0.044))


# --- Corps -----------------------------------------------------------------------

def legs(b, s, p):
    """Pose les jambes et renvoie la hauteur du bassin (le pied le plus bas touche le sol)."""
    thigh = shin = 0.196 * s.get("leg", 1)
    wide = s.get("wide", 1.0)
    trouser, shoe, sole = cloth(s["pants"]), mat(s["shoes"], 0.5, coat=0.2), mat(s.get("sole", "#e8e6e1"), 0.6)
    joints, low = [], 0.0
    for k, side in enumerate((-1, 1)):
        swing, bend = (math.radians(v) for v in p["legs"][2 * k:2 * k + 2])
        hip = Vector((side * 0.078 * wide, 0, 0))
        knee = hip + Vector((side * 0.008, -math.sin(swing), -math.cos(swing))) * thigh
        ankle = knee + Vector((side * 0.004, -math.sin(swing - bend), -math.cos(swing - bend))) * shin
        joints.append((side, hip, knee, ankle, swing - bend))
        low = min(low, ankle.z - 0.065)
    height = -low + p["lift"]
    with b.within(move(0, 0, height)):
        for side, hip, knee, ankle, pitch in joints:
            w = wide
            b.limb(trouser, [hip + Vector((0, 0, 0.05)), (hip + knee) / 2, knee, (knee + ankle) / 2, ankle + Vector((0, 0, 0.0))],
                   [0.084 * w, 0.084 * w, 0.066 * w, 0.066 * w, 0.058 * w], 16, 4)
            tilt = max(-35, min(35, math.degrees(pitch) * 0.6))
            with b.within(Matrix.Translation(ankle), turn("Z", side * (6 + p["feet"])), turn("X", -tilt)):
                b.sphere(shoe, 0, -0.045, -0.022, 1, 10, 18, (0.066 * w, 0.105, 0.052))
                b.sphere(shoe, 0, 0.01, 0.002, 1, 10, 16, (0.062 * w, 0.066, 0.062))
                for z0, z1, grow in ((-0.066, -0.036, 0.0),):  # semelle : contour du pied
                    ring = [(math.sin(math.tau * k / 20) * (0.066 * w + grow), -0.036 - math.cos(math.tau * k / 20) * (0.112 + grow)) for k in range(20)]
                    b._push(sole, [(x, y, z) for z in (z0, z1) for x, y in ring], [(k, (k + 1) % 20, 20 + (k + 1) % 20, 20 + k) for k in range(20)] + [tuple(range(20)), tuple(range(20, 40))])
    return height


def torso_rings(s, grow=0.0):
    w, belly = s.get("wide", 1.0), s.get("belly", 0.0)
    return [(0, 0, -0.03, 0.148 * w + grow, 0.108 * w + grow + belly * 0.5), (0, 0, 0.08, 0.145 * w + grow, 0.106 * w + grow + belly),
            (0, 0, 0.2, 0.158 * w + grow, 0.114 * w + grow + belly * 0.8), (0, 0, 0.3, 0.168 * w + grow, 0.112 * w + grow + belly * 0.2),
            (0, 0, 0.37, 0.148 * w + grow, 0.098 + grow), (0, 0.004, 0.42, 0.088 + grow, 0.08 + grow), (0, 0.004, 0.45, 0.062 + grow, 0.062 + grow)]


def front(s, x, z, grow=0.0):
    """Point de la poitrine, pour y poser fermeture, bandes et logos."""
    rings = torso_rings(s, grow)
    for low, high in zip(rings, rings[1:]):
        if low[2] <= z <= high[2]:
            t = (z - low[2]) / (high[2] - low[2])
            rx, ry, y0 = (low[i] + (high[i] - low[i]) * t for i in (3, 4, 1))
            return Vector((x, y0 - ry * math.sqrt(max(1 - (x / rx) ** 2, 0)) - 0.004, z))
    return Vector((x, -0.1, z))


def body(b, s, p):
    top = s["top"]
    kind, color = top[0], top[1]
    fabric = leather(color) if s.get("leather") else cloth(color)
    under = cloth(s.get("shirt", "#22242e"))
    b.limb(skin(s["skin"]), [(0, 0.004, 0.38), (0, 0.0, 0.46), (0, -0.004, 0.53)], [0.062, 0.056, 0.058], 12, 3)
    grow = 0.016 if kind != "maillot" else 0.0
    b.loft(under if kind in ("ouvert", "manteau_ouvert", "blouse") else fabric, torso_rings(s, 0.004), 26, 4)
    trim = mat(s.get("trim", "#d8dbe6"), 0.4, glow=s.get("trim_glow", 0))
    if kind in ("veste", "ouvert"):
        arc = (0.0, 1.0) if kind == "veste" else (0.075, 0.925)
        b.loft(fabric, torso_rings(s, grow), 26, 4, arc, caps=False)
        b.loft(cloth(s.get("hem", color)), [(0, 0, -0.05, 0.158 * s.get("wide", 1), 0.118 * s.get("wide", 1) + s.get("belly", 0) * 0.5), (0, 0, 0.0, 0.172 * s.get("wide", 1), 0.132 * s.get("wide", 1) + s.get("belly", 0) * 0.5), (0, 0, 0.03, 0.166 * s.get("wide", 1), 0.126 * s.get("wide", 1) + s.get("belly", 0) * 0.6)], 26, 3, arc, caps=False)
        if kind == "veste":
            b.limb(trim, [front(s, 0, z, grow) for z in (0.0, 0.1, 0.2, 0.3, 0.38)], [0.007] * 5, 8, 3)
    if kind in ("manteau", "manteau_ouvert", "blouse", "robe"):
        w, flare, sway = s.get("wide", 1), s.get("flare", 0.07), p["sway"] * 0.06
        length = s.get("length", 0.3)
        arc = (0.0, 1.0) if kind == "robe" else (0.045, 0.955) if kind == "manteau" else (0.1, 0.9)
        if kind != "robe":
            b.loft(fabric, torso_rings(s, grow), 26, 4, arc if kind != "manteau" else (0.0, 1.0), caps=False)
        skirt = [(0, 0, 0.1, 0.163 * w, 0.126 * w + s.get("belly", 0)), (0, 0.004, 0.0, 0.176 * w, 0.14 * w + s.get("belly", 0) * 0.8),
                 (0, 0.01 + sway * 0.5, -length * 0.5, (0.18 + flare * 0.5) * w, (0.15 + flare * 0.5) * w), (0, 0.016 + sway, -length, (0.19 + flare) * w, (0.16 + flare) * w)]
        b.loft(fabric, skirt, 30, 4, arc, caps=False)
        for side in ((arc[0], arc[1]) if kind != "robe" else ()):
            angle = math.tau * side - math.pi / 2
            edge = [(x + rx * math.cos(angle), y + ry * math.sin(angle), z) for x, y, z, rx, ry in skirt]
            b.limb(trim, edge, [0.008] * 4, 8, 4)
        hem = []
        for k in range(25):
            angle = math.tau * (arc[0] + (arc[1] - arc[0]) * k / 24) - math.pi / 2
            x, y, z, rx, ry = skirt[-1]
            hem.append((x + rx * math.cos(angle), y + ry * math.sin(angle), z))
        b.limb(fabric, hem, [0.011] * 25, 8, 1)
        if kind == "manteau":
            b.limb(trim, [front(s, 0, z, grow) for z in (0.06, 0.16, 0.26, 0.36)], [0.008] * 4, 8, 3)
    collar = s.get("collar", "col")
    if collar == "col":
        b.loft(fabric, [(0, 0.004, 0.4, 0.098, 0.088), (0, 0.006, 0.44, 0.088, 0.082), (0, 0.01, 0.49, 0.096, 0.088)], 22, 3, (0.07, 0.93), caps=False)
        ring = [(math.sin(math.tau * u) * 0.096, 0.01 - math.cos(math.tau * u) * 0.088, 0.49) for u in (0.07 + 0.86 * k / 12 for k in range(13))]
        b.limb(fabric, ring, [0.011] * 13, 8, 1)
        for u in (0.07, 0.93):
            b.limb(fabric, [(math.sin(math.tau * u) * rx, y - math.cos(math.tau * u) * ry, z) for y, z, rx, ry in ((0.004, 0.395, 0.1, 0.09), (0.006, 0.44, 0.088, 0.082), (0.01, 0.49, 0.096, 0.088))], [0.011] * 3, 8, 3)
    elif collar == "capuche":
        ring = [(math.sin(math.tau * u) * 0.125, 0.012 - math.cos(math.tau * u) * (0.1 if math.cos(math.tau * u) > 0 else 0.13), 0.415 + 0.03 * (1 - math.cos(math.tau * u))) for u in (k / 16 for k in range(17))]
        b.limb(cloth(s.get("hood", color)), ring, [0.032 + 0.016 * (1 - math.cos(math.tau * k / 16)) / 2 for k in range(17)], 12, 2)
        b.sphere(cloth(s.get("hood", color)), 0, 0.13, 0.39, 1, 12, 18, (0.105, 0.065, 0.085))
    elif collar == "echarpe":
        scarf = cloth(s["scarf"])
        for z, grow_ring in ((0.43, 0.0), (0.475, -0.008)):
            ring = [(math.sin(math.tau * k / 14) * (0.108 + grow_ring), 0.0 - math.cos(math.tau * k / 14) * (0.1 + grow_ring), z + 0.008 * math.sin(k * 1.7)) for k in range(15)]
            b.limb(scarf, ring, [0.036] * 15, 12, 2)
        b.limb(scarf, [(0.05, -0.1, 0.43), (0.075, -0.15, 0.33), (0.07 + p["sway"] * 0.02, -0.15, 0.2)], [0.035, 0.04, 0.03], 12, 4, 0.45, (1, 0, 0))


def arms(b, s, p):
    """Bras ; renvoie le repère de chaque main (pour tenir un objet)."""
    w = s.get("wide", 1.0)
    color = s.get("sleeves", s["top"][1])
    sleeve = leather(color) if s.get("leather") else cloth(color)
    upper, lower, hands = 0.17, 0.155, []
    for k, side in enumerate((-1, 1)):
        swing, bend = p["arms"][2 * k:2 * k + 2]
        frame = move(side * 0.146 * w, 0, 0.338) @ turn("Y", -side * p["out"][k]) @ turn("X", -swing)
        elbow = frame @ move(0, 0, -upper) @ turn("X", -bend)
        wrist = elbow @ move(0, 0, -lower)
        points = [frame @ Vector((0, 0, 0.0)), frame @ Vector((0, 0, -upper * 0.55)), elbow.translation, (elbow.translation + wrist.translation) / 2, wrist.translation]
        metal = s.get("robot_arm") == side
        material = mat("#aab2c6", 0.25, 0.9) if metal else sleeve
        bare = s.get("bare") and not metal
        b.limb(skin(s["skin"]) if bare else material, points, [0.064 * w, 0.061 * w, 0.054 * w, 0.052 * w, 0.047 * w] if not metal else [0.05, 0.045, 0.04, 0.042, 0.03], 14, 5)
        if bare:
            b.limb(sleeve, points[:2], [0.07 * w, 0.066 * w], 14, 3)
        if metal:
            for q in (points[0], points[2], points[4]):
                b.sphere(mat("#3a4054", 0.3, 0.8), *q, 0.05, 10, 14)
                b.sphere(mat(s["accent"], glow=6), q.x + side * 0.04, q.y - 0.02, q.z, 0.014, 6, 8)
        glove = mat(s["gloves"], 0.5, coat=0.2) if "gloves" in s else skin(s["skin"])
        with b.within(wrist):
            b.sphere(glove if not metal else mat("#aab2c6", 0.25, 0.9), 0, -0.004, -0.032, 1, 10, 14, (0.036, 0.042, 0.048))
            b.limb(glove if not metal else mat("#aab2c6", 0.25, 0.9), [(-side * 0.018, -0.02, -0.02), (-side * 0.026, -0.046, -0.04)], [0.015, 0.012], 8, 1)
            if not bare and not metal:
                b.cylinder(mat(s.get("cuff", color), 0.7), 0, 0, -0.012, 0.022, 0.05 * w, 0.053 * w, 16)
        if s.get("band"):
            at = frame @ move(0, 0, -upper * 0.55)
            with b.within(at):
                b.cylinder(mat(s["band"], glow=s.get("band_glow", 5)), 0, 0, -0.016, 0.016, 0.0665 * w, 0.0675 * w, 20)
        hands.append(wrist @ move(0, 0, -0.035))
    return hands


def extras(b, s, p):
    """Accessoires du buste : sac, tablier, harnais, lunettes de travail…"""
    grow = 0.02
    for item in s.get("gear", []):
        kind, *rest = item
        if kind == "sac":  # sacoche de livreur, sangle en travers du torse
            strap = leather(rest[0])
            pts = []
            for u in range(17):
                a = math.tau * u / 16
                x, z = math.cos(a) * 0.16, 0.2 + math.cos(a) * -0.17
                y = -math.sin(a) * (0.145 if math.sin(a) > 0 else 0.14)
                pts.append((x * s.get("wide", 1), y, z + 0.03))
            b.limb(strap, pts, [0.014] * 17, 8, 2, 1.4)
            with b.within(move(0.19, 0.05, -0.01), turn("Z", 12)):
                b.box(strap, -0.055, 0.055, -0.13, 0.13, -0.1, 0.1, 0.025)
                b.box(mat(rest[1], glow=6), 0.054, 0.06, -0.09, 0.09, 0.02, 0.035, 0.002)
                b.box(leather(rest[2] if len(rest) > 2 else rest[0]), 0.0, 0.062, -0.12, 0.12, 0.04, 0.105, 0.02)
        elif kind == "caisse_dos":  # caisson de livraison
            with b.within(move(0, 0.235, 0.2), turn("X", -4)):
                b.box(mat(rest[0], 0.55), -0.16, 0.16, -0.1, 0.1, -0.17, 0.17, 0.03)
                b.box(mat(rest[1], glow=6), -0.12, 0.12, 0.1, 0.104, 0.06, 0.08, 0.002)
        elif kind == "tablier":
            b.loft(cloth(rest[0]), torso_rings(s, grow + 0.008)[:4] , 26, 4, (-0.2, 0.2), caps=False)
            b.loft(cloth(rest[0]), [(0, 0, 0.0, 0.185 * s.get("wide", 1), 0.15 * s.get("wide", 1)), (0, 0, -0.2, 0.2 * s.get("wide", 1), 0.17 * s.get("wide", 1))], 26, 2, (-0.18, 0.18), caps=False)
        elif kind == "ceinture":
            ring = [(math.sin(math.tau * k / 20) * (0.168 * s.get("wide", 1) + grow), -math.cos(math.tau * k / 20) * (0.126 * s.get("wide", 1) + grow + s.get("belly", 0)), 0.03) for k in range(21)]
            b.limb(leather(rest[0]), ring, [0.02] * 21, 8, 1, 1.3)
            b.box(mat(rest[1], 0.3, 0.8), -0.025, 0.025, -0.165 - s.get("belly", 0), -0.14 - s.get("belly", 0), 0.008, 0.052, 0.006)
        elif kind == "lunettes":  # sur le front
            pass
        elif kind == "bandes":  # bandes réfléchissantes
            for z in rest[1:]:
                ring = []
                for k in range(33):
                    a = math.tau * k / 32
                    rings = torso_rings(s, 0.02)
                    for low, high in zip(rings, rings[1:]):
                        if low[2] <= z <= high[2]:
                            t = (z - low[2]) / (high[2] - low[2])
                            rx, ry = (low[i] + (high[i] - low[i]) * t for i in (3, 4))
                    ring.append((math.sin(a) * rx, -math.cos(a) * ry, z))
                b.limb(mat(rest[0], glow=s.get("band_glow", 4)), ring, [0.01] * 33, 8, 1, 1.6)
        elif kind == "logo":
            at = front(s, 0.075, 0.28, 0.02)
            b.sphere(mat(rest[0], glow=rest[1] if len(rest) > 1 else 6), *at, 0.018, 8, 12, (1, 0.5, 1))
        elif kind == "cravate":
            b.limb(mat(rest[0], 0.5), [front(s, 0, 0.39, 0.01), front(s, 0, 0.28, 0.012), front(s, 0, 0.1, 0.012)], [0.014, 0.022, 0.026], 8, 4, 0.5, (1, 0, 0))


def face_gear(b, s):
    for item in s.get("glasses", []) and [s["glasses"]]:
        kind, color = item[0], item[1]
        if kind == "front":  # lunettes de soudeur relevées
            for side in (-1, 1):
                with b.within(on_face(side * 21, 36, 1.16)):
                    b.cylinder(mat("#2a2e3c", 0.35, 0.6), 0, 0, -0.0, 0.0, 0.05)
                    b.sphere(mat("#2a2e3c", 0.35, 0.6), 0, 0, 0, 1, 10, 18, (0.056, 0.03, 0.05))
                    b.sphere(mat(color, 0.1, glow=2.5, coat=1.0), 0, -0.016, 0, 1, 10, 18, (0.04, 0.022, 0.035))
            strap = [(y, 36 - abs(y) * 0.13) for y in range(-180, 181, 20)]
            b.limb(leather("#3a2f35"), [head_point(y, q, 1.13) for y, q in strap], [0.014] * len(strap), 8, 2, 1.4)
        elif kind == "vue":
            rim = mat(color, 0.3, 0.6)
            for side in (-1, 1):
                with b.within(on_face(side * 24, -5, 1.07)):
                    ring = [(math.cos(math.tau * k / 18) * 0.05, 0, math.sin(math.tau * k / 18) * 0.044) for k in range(19)]
                    b.limb(rim, ring, [0.0055] * 19, 6, 1)
                b.limb(rim, [head_point(side * 41, -2, 1.07), head_point(side * 66, 2, 1.08), head_point(side * 92, 2, 1.06)], [0.005] * 3, 6, 3)
            b.limb(rim, [head_point(-9, -2, 1.08), head_point(0, 0, 1.085), head_point(9, -2, 1.08)], [0.005] * 3, 6, 3)
        elif kind == "visiere":
            pts = [(y, -2) for y in range(-64, 65, 8)]
            b.limb(mat(color, 0.1, glow=3.5, coat=1.0), [head_point(y, q, 1.09) for y, q in pts], [0.036] * len(pts), 10, 1, 1.0)
    beard = s.get("beard")
    if beard:
        hairs, r = mat(beard[1], 0.75, sheen=0.4), rng("barbe", s["id"])
        if beard[0] == "pleine":
            skull_part(b, hairs)
            for k in range(20):
                yaw = -68 + 136 * k / 19
                drop = 0.1 * math.cos(math.radians(yaw)) + 0.03
                start = head_point(yaw, -26, 1.03)
                mid = head_point(yaw * 0.9, -52, 1.1)
                b.limb(hairs, [start, mid, mid + Vector((0, -0.01, -drop * r.uniform(0.8, 1.2)))], [0.03, 0.042, 0.008], 8, 4)
            for side in (-1, 1):
                b.limb(hairs, [head_point(side * 2, -24, 1.07), head_point(side * 12, -27, 1.1), head_point(side * 22, -36, 1.07)], [0.016, 0.022, 0.006], 8, 4)
        else:  # barbe de trois jours
            skull_part(b, mat(beard[1], 0.9), 1.008)


def skull_part(b, material, lift=1.035):
    """Bas du visage (barbe) : de la mâchoire au menton, sans couvrir la bouche."""
    verts, faces, sides, rings = [], [], 24, 8
    for j in range(rings + 1):
        for k in range(sides + 1):
            yaw = -84 + 168 * k / sides
            high = -20 - 22 * math.exp(-(yaw / 17) ** 2) if abs(yaw) < 60 else -20 + (abs(yaw) - 60) * 1.1
            verts.append(tuple(head_point(yaw, high + (-86 - high) * j / rings, lift)))
    for j in range(rings):
        for k in range(sides):
            a = j * (sides + 1) + k
            faces.append((a, a + 1, a + sides + 2, a + sides + 1))
    b._push(material, verts, faces, True)


def spirit(name, dark, rim, power=2.6, fade=None):
    """Matière des Ombres et des hologrammes : corps sombre, contour lumineux, pieds qui s'effacent."""
    n = Nodes(name)
    facing = n("LayerWeight", Blend=0.42).outputs["Facing"]
    color = n.ramp(facing, (0.0, dark), (0.3, dark), (0.95, rim))
    if fade is not None:
        height = n("SeparateXYZ", Vector=n("TexCoord").outputs["Object"]).outputs[2]
        n.link(n.ramp(n("MapRange", Value=height, _1=fade[0], _2=fade[1]), (0.0, 0.0), (1.0, 1.0)), n.shader.inputs["Alpha"])
    return n.done(Base_Color=dark, Roughness=0.7, Emission_Color=color, Emission_Strength=power)


def person(b, s, pose=None):
    """Construit le personnage `s` dans la pose voulue ; renvoie le repère de ses mains."""
    if "spirit" in s:  # tout le corps dans une seule matière, sauf ce qui brille
        alone = Builder()
        alone.matrix = b.matrix.copy()
        hands = person(alone, {k: v for k, v in s.items() if k != "spirit"}, pose)
        for (name, smooth), (verts, faces) in alone.parts.items():
            own = bpy.data.materials[name]
            lit = own.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value > 0
            before, b.matrix = b.matrix, Matrix()
            b._push(own if lit else s["spirit"](), verts, faces, smooth)
            b.matrix = before
        return hands
    p = {**REST, **(pose or {})}
    size = s.get("size", 1.0)
    with b.within(turn("Z", p["yaw"]), Matrix.Scale(size, 4)):
        hip = legs(b, s, p)
        with b.within(move(0, 0, hip), turn("X", p["lean"]), turn("Z", p["twist"])):
            body(b, s, p)
            extras(b, s, p)
            hands = [b.matrix @ hand for hand in arms(b, s, p)]
            yaw, nod, tilt = p["head"]
            with b.within(move(0, -0.012, 0.675), turn("Z", yaw), turn("X", nod), turn("Y", tilt), Matrix.Scale(s.get("head", 1.0) * 1.1, 4)):
                face(b, s, p)
                if "hair" in s:
                    hair(b, s)
                if "hat" in s:
                    headwear(b, s, p)
                face_gear(b, s)
    return hands


# --- Distribution ------------------------------------------------------------------

def shadow():
    return _once("ombre", lambda: spirit("ombre", "#1b1040", "#b07aff", 1.9))


def hologram():
    return _once("hologramme", lambda: spirit("hologramme", "#a8641c", "#ffe9a8", 1.25))


def night():
    return _once("nuit", lambda: spirit("nuit", "#12123a", "#7f8cff", 1.5))


def _once(name, make):
    return bpy.data.materials.get(name) or make()


CAST = {
    "kael": {"skin": "#d79a72", "hair": ("fou", "#1f1a26", "#f0a63c"), "eyes": "#7a4a22", "top": ("veste", "#e8932c"), "hem": "#22242e", "sleeves": "#e8932c",
             "cuff": "#22242e", "collar": "capuche", "hood": "#262a36", "trim": "#e9f6ff", "trim_glow": 3, "pants": "#262a38", "shoes": "#eceae4", "sole": "#f0a63c",
             "gloves": "#22242e", "band": "#dff4ff", "band_glow": 3, "gear": [("sac", "#2b2f3d", "#ffc45e", "#3a3f50")], "walk": 8},
    "ines": {"skin": "#d79a72", "hair": ("long", "#1f1a26", "#3a2c3a"), "eyes": "#7a4a22", "top": ("blouse", "#f2efe8"), "shirt": "#e9a93c", "trim": "#ffcf6e", "trim_glow": 5,
             "pants": "#3a3550", "shoes": "#e8e4dc", "lips": "#a24a4a", "length": 0.26, "flare": 0.05, "wide": 0.9},
    "aube": {"skin": "#ffe9c4", "hair": ("carre", "#ffdf9a", "#fff3cf"), "eyes": "#c98a2e", "top": ("robe", "#fff6e0"), "pants": "#fff6e0", "shoes": "#ffe2a0", "collar": "col", "length": 0.34,
             "flare": 0.06, "wide": 0.88, "trim": "#fff3cf", "gear": [("logo", "#ffffff", 10)], "spirit": hologram, "glare": "#ffffff"},
    "orso": {"skin": "#c98d6a", "hair": ("ras", "#8b8f99"), "hat": ("bonnet", "#2f4d63", "#3d6480"), "brow": "#9a9ea8", "beard": ("pleine", "#b9bcc4"), "old": True, "eyes": "#3d5a6c",
             "top": ("ouvert", "#d9682b"), "shirt": "#39455a", "sleeves": "#39455a", "collar": "col", "pants": "#2f3340", "shoes": "#4a3a30", "sole": "#2a2320", "wide": 1.28, "size": 1.08,
             "belly": 0.03, "gear": [("bandes", "#fff0b8", 0.12, 0.26)], "band_glow": 1.5, "gloves": "#6b5138", "nose": 0.032, "brows": 1.5},
    "mira": {"skin": "#b9764f", "hair": ("cote", "#8a3ff0", "#c07bff"), "brow": "#2a1c30", "eyes": "#2f8f86", "top": ("maillot", "#20222d"), "collar": None, "bare": True, "sleeves": "#20222d",
             "robot_arm": 1, "accent": "#2fe6ff", "pants": "#3d4257", "shoes": "#1d1f28", "sole": "#c07bff", "wide": 0.94, "lips": "#8a3550", "glasses": ("front", "#2fe6ff"),
             "gear": [("ceinture", "#5a3f30", "#d8b25c"), ("tablier", "#4b3a56")]},
    "sahar": {"skin": "#c48a63", "hair": ("chignon", "#3a2c33", "#8d8490"), "eyes": "#3c2a20", "top": ("blouse", "#2f9c95"), "shirt": "#f0ece4", "trim": "#baf7ea", "trim_glow": 2, "pants": "#31364a",
              "shoes": "#e6e3dd", "length": 0.3, "wide": 0.95, "old": True, "glasses": ("vue", "#e0b04f"), "accent": "#e0b04f", "lips": "#9a4440", "gear": [("logo", "#ff5a6e", 7)]},
    "lou": {"skin": "#ecc3a0", "hair": ("bob", "#f2c75c", "#ffe39a"), "brow": "#b98a3a", "eyes": "#3f7f52", "top": ("veste", "#a9d832"), "hem": "#23262f", "collar": "capuche", "hood": "#a9d832",
            "trim": "#23262f", "pants": "#3b3f55", "shoes": "#ff5fa8", "sole": "#ffffff", "hat": ("casque", "#23262f"), "accent": "#a9ff3a", "size": 0.9, "wide": 0.95, "head": 1.07, "lid": -48},
    "achour": {"skin": "#c99a78", "hat": ("voile", "#a33b5e", "#f0c060"), "old": True, "brow": "#b0a8a8", "eyes": "#4a3a30", "top": ("robe", "#2f6a72"), "trim": "#f0c060",
               "pants": "#2c3a44", "shoes": "#5a3a40", "length": 0.4, "flare": 0.05, "size": 0.88, "wide": 1.08, "head": 1.04, "glasses": ("vue", "#d9b060"), "lips": "#9a5048"},
    "tomas": {"skin": "#d8a582", "hair": ("court", "#4a3528"), "hat": ("casquette", "#2f6fd0", "#1f4f9a"), "beard": ("courte", "#8c6a54"), "eyes": "#4a6a82", "top": ("veste", "#2f6fd0"), "hem": "#1d2c4a",
              "cuff": "#1d2c4a", "collar": "col", "trim": "#cfe2ff", "pants": "#4a4642", "shoes": "#6a5a4c", "wide": 1.03, "gear": [("bandes", "#dfeaff", 0.16)], "band_glow": 1.2, "lid": -32},
    "ana": {"skin": "#d8a582", "hair": ("queue", "#4a3022", "#6a4632"), "eyes": "#4a6a82", "top": ("manteau", "#ffc933"), "trim": "#fff0b0", "collar": "capuche", "hood": "#ffc933", "pants": "#4a6fb0",
            "shoes": "#e0453a", "sole": "#ffffff", "length": 0.24, "flare": 0.07, "size": 0.7, "head": 1.2, "accent": "#e0453a", "lid": -52},
    "eve": {"skin": "#e6bfa4", "hair": ("carre", "#dfe3ec", "#ffffff"), "brow": "#9ea3b0", "eyes": "#5d7f9c", "top": ("blouse", "#f2eee6"), "shirt": "#2b2733", "trim": "#e6b04a", "trim_glow": 1.5, "collar": "col",
            "pants": "#2b2733", "shoes": "#d8a848", "sole": "#8a6a2a", "length": 0.38, "flare": 0.02, "wide": 0.9, "size": 1.06, "lips": "#a8323e", "gloves": "#2b2733", "lid": -34,
            "gear": [("logo", "#ffcf6e", 8), ("ceinture", "#d8a848", "#ffe2a0")]},
    "nocturne": {"skin": "#1a1a30", "hat": ("capuche", "#15152a"), "glare": "#cfd6ff", "top": ("robe", "#15152a"), "trim": "#6c78ff", "collar": "echarpe", "scarf": "#22224a", "pants": "#101022", "shoes": "#101022",
                 "length": 0.46, "flare": 0.1, "size": 1.08, "wide": 1.05, "gloves": "#2a2a50", "spirit": night},
    "ombre": {"skin": "#1a1430", "hair": ("court", "#1a1430"), "glare": "#c79bff", "top": ("manteau", "#1a1430"), "collar": "col", "pants": "#1a1430", "shoes": "#1a1430", "length": 0.28, "spirit": shadow},
    "docker": {"skin": "#8a5a3e", "hair": ("ras", "#1a1416"), "hat": ("casquette", "#f2c230", "#d8a51c"), "eyes": "#3a2418", "top": ("ouvert", "#f2c230"), "shirt": "#5a6a86", "sleeves": "#5a6a86", "pants": "#3a4254",
               "shoes": "#6b4a30", "wide": 1.22, "size": 1.06, "gloves": "#d98a3a", "gear": [("bandes", "#ffffff", 0.14, 0.27)], "band_glow": 1.5, "beard": ("courte", "#3a2a24")},
    "fatou": {"skin": "#6e452f", "hair": ("boucle", "#1c1518"), "eyes": "#2a1a12", "top": ("veste", "#58c6a9"), "hem": "#2f8f78", "trim": "#eafff8", "collar": "col", "pants": "#3d4356", "shoes": "#f0ece4",
              "gloves": "#ffd23a", "wide": 1.06, "gear": [("tablier", "#2f8f78"), ("logo", "#ffffff", 3)], "lips": "#7a2f38"},
    "gamin": {"skin": "#a06a48", "hair": ("boucle", "#241a1c"), "curls": 260, "hat": ("casquette", "#e0453a", "#b02f2a"), "eyes": "#3a2418", "top": ("veste", "#5a62d8"), "hem": "#2a2d50", "collar": "capuche", "hood": "#3f46a8",
              "trim": "#dfe2ff", "pants": "#3a3f52", "shoes": "#ffffff", "sole": "#e0453a", "size": 0.72, "head": 1.18, "walk": 8, "lid": -52},
    "habitant": {"skin": "#d1a184", "hair": ("ras", "#8b8078"), "hat": ("bonnet", "#7a3f3a", "#94504a"), "beard": ("pleine", "#8f857c"), "old": True, "brow": "#8f857c", "eyes": "#5a6a50", "top": ("manteau", "#5f5a48"),
                 "trim": "#c9b98a", "collar": "echarpe", "scarf": "#9a5a3a", "pants": "#3b3a3a", "shoes": "#4a3c34", "length": 0.3, "gloves": "#4a3c34", "wide": 1.05},
    "infirmier": {"skin": "#b98560", "hair": ("court", "#1e1a1e"), "eyes": "#3a2a20", "top": ("veste", "#7fd6d0"), "hem": "#4fa9a6", "trim": "#ffffff", "collar": None, "pants": "#4fa9a6", "shoes": "#ffffff",
                  "bare": True, "sleeves": "#7fd6d0", "gear": [("logo", "#ff5a6e", 5)], "lid": -30},
    "livreur": {"skin": "#c08a66", "hair": ("court", "#2a1f1c"), "hat": ("casquette", "#35b06a", "#237a48"), "eyes": "#3a2a1c", "top": ("veste", "#35b06a"), "hem": "#1f2e28", "collar": "col", "trim": "#eafff0", "pants": "#2c3038",
                "shoes": "#22242c", "sole": "#35b06a", "gear": [("caisse_dos", "#35b06a", "#eafff0")]},
    "passant": {"skin": "#d9a888", "hair": ("court", "#5a4030"), "eyes": "#4a5a6a", "top": ("manteau", "#5f6f8f"), "trim": "#9fb0d0", "collar": "echarpe", "scarf": "#c0392b", "pants": "#2b2f3d", "shoes": "#33262a",
                "length": 0.33, "glasses": ("vue", "#22242c"), "walk": 8},
    "passante": {"skin": "#f0c8aa", "hair": ("carre", "#c0452e", "#e0603e"), "brow": "#8a3422", "eyes": "#3f7a5a", "top": ("manteau", "#e0559a"), "trim": "#ffd0e6", "trim_glow": 1, "collar": "col", "pants": "#2b2440", "shoes": "#2b2440",
                 "length": 0.3, "wide": 0.9, "lips": "#c03048", "walk": 8},
    "pretre": {"skin": "#a8765a", "hair": ("ras", "#9a948e"), "beard": ("courte", "#9a948e"), "old": True, "brow": "#8a847e", "eyes": "#4a3628", "top": ("robe", "#2a2636"), "trim": "#e0b04f", "collar": "echarpe", "scarf": "#e0b04f",
               "pants": "#2a2636", "shoes": "#1c1a22", "length": 0.44, "flare": 0.05, "wide": 1.05},
    "vigile": {"skin": "#c89a7a", "hat": ("casquette", "#f2eee6", "#d8a848"), "hair": ("ras", "#2a2428"), "eyes": "#3a3a3a", "top": ("veste", "#f2eee6"), "hem": "#d8a848", "cuff": "#d8a848", "trim": "#ffcf6e", "trim_glow": 3,
               "collar": "col", "pants": "#3a3746", "shoes": "#1e1d24", "sole": "#1e1d24", "gloves": "#2b2733", "wide": 1.24, "size": 1.08, "glasses": ("visiere", "#ffb03a"), "gear": [("ceinture", "#2b2733", "#ffcf6e")]},
    "voisine": {"skin": "#e0b090", "hair": ("chignon", "#a06a3c", "#c08a54"), "eyes": "#5a4a2a", "top": ("robe", "#c77fd0"), "trim": "#f3d6f7", "collar": "col", "pants": "#c77fd0", "shoes": "#f0b6d8", "length": 0.36, "wide": 1.1,
                "accent": "#f0b6d8", "lips": "#b0405a"},
}
CAST["ines_holo"] = {**CAST["ines"], "spirit": hologram, "glare": "#ffffff"}
for _name, _spec in CAST.items():
    _spec["id"] = _name


# --- Le chat -------------------------------------------------------------------------

def cat(b, pose):
    """Photon, le chat d'Inès : noir, yeux d'ambre, collier lumineux."""
    fur, eye = mat("#1c1a24", 0.55, sheen=0.5), mat("#ffc04a", glow=7)
    step, sit = pose.get("step"), pose.get("sit", 0)
    with b.within(turn("Z", pose.get("yaw", 0)), Matrix.Scale(0.92, 4)):
        b.limb(fur, [(0, 0.17, 0.2), (0, 0.06, 0.215), (0, -0.07, 0.215), (0, -0.15, 0.24)], [0.085, 0.092, 0.086, 0.07], 16, 5)
        for k, (x, y) in enumerate(((-0.05, -0.12), (0.05, -0.12), (-0.055, 0.15), (0.055, 0.15))):
            swing = 0 if step is None else 0.07 * math.sin(math.tau * (step + (0.5 if k in (1, 2) else 0)))
            up = 0 if step is None else max(0, math.cos(math.tau * (step + (0.5 if k in (1, 2) else 0)))) * 0.03
            b.limb(fur, [(x, y, 0.18), (x, y + 0.01 + swing * 0.4, 0.1), (x, y + swing, 0.022 + up), (x, y - 0.03 + swing, 0.02 + up)], [0.045, 0.032, 0.026, 0.024], 10, 4)
        sway = pose.get("tail", 0)
        b.limb(fur, [(0, 0.2, 0.22), (sway * 0.06, 0.32, 0.3), (sway * 0.14, 0.34, 0.44), (sway * 0.22, 0.28, 0.52)], [0.032, 0.028, 0.026, 0.018], 10, 6)
        with b.within(move(0, -0.2, 0.335), turn("Z", pose.get("look", 0)), turn("X", pose.get("nod", 0))):
            b.sphere(fur, 0, 0, 0, 1, 14, 20, (0.108, 0.094, 0.092))
            b.sphere(fur, 0, -0.07, -0.028, 1, 10, 14, (0.046, 0.038, 0.032))
            b.sphere(mat("#e08a90", 0.5), 0, -0.108, -0.016, 0.009, 6, 8)
            for side in (-1, 1):
                b.limb(fur, [(side * 0.062, 0.0, 0.062), (side * 0.078, -0.004, 0.11), (side * 0.086, -0.006, 0.15)], [0.042, 0.03, 0.006], 10, 4, 0.55, (1, 0, 0))
                b.sphere(eye, side * 0.044, -0.078, 0.012, 1, 10, 14, (0.021, 0.014, 0.024 if not pose.get("blink") else 0.004))
                if not pose.get("blink"):
                    b.sphere(mat("#0a0708", 0.2), side * 0.044, -0.0905, 0.012, 1, 8, 10, (0.006, 0.005, 0.018))
        b.cylinder(mat("#2fe6ff", glow=5), 0, -0.155, 0.255, 0.272, 0.071, 0.071, 20)


# --- Planches --------------------------------------------------------------------------

YAW = {"down": 0, "up": 180, "left": -68, "right": 68}  # de trois quarts : le visage reste visible
FRAME = (1.25, 1.6875)  # en cases ; les pieds sont à FEET du bas
FEET = 0.2


def stride(t):
    """Pose de marche à l'instant t du cycle (0 à 1)."""
    a = math.tau * t
    left, right = math.sin(a), math.sin(a + math.pi)
    bend = lambda q: 6 + 46 * max(0, math.cos(a + q)) ** 1.5
    return {"legs": (34 * left, bend(0), 34 * right, bend(math.pi)), "arms": (30 * right, 26 + 12 * max(right, 0), 30 * left, 26 + 12 * max(left, 0)),
            "lean": 5, "twist": 5 * left, "head": (-5 * left, -3, 0), "sway": 0.6 * abs(left), "out": (8, 8)}


def frames(spec):
    """Colonnes d'une planche : repos, souffle, clin d'œil, geste, puis la marche."""
    still = [{}, {"lift": 0.0, "arms": (6, 17, 6, 17), "out": (13, 13), "head": (0, -3, 0)}, {"eyes": "shut"},
             {"arms": (8, 20, 62, 78), "out": (10, 20), "head": (0, 4, 5), "mood": "content" if spec["id"] not in ("eve", "tomas", "vigile") else "calme"}]
    count = spec.get("walk", 4)
    return still + [stride(k / count) for k in range(count)]


def cat_frames():
    return [{"tail": -0.4}, {"tail": 0.5, "nod": -3}, {"blink": True, "tail": 0.2}, {"nod": 12, "tail": 1, "look": 12}] + [{"step": k / 8, "tail": math.sin(math.tau * k / 8) * 0.5} for k in range(8)]


def studio(elevation=27.0):
    """Lumière de studio commune aux personnages : claire de face, contours froid et chaud."""
    light("SUN", (0, 0, 9), "#fff2e2", 3.1, 0.35, aim((0, 0, 0), (0.55, 0.95, -0.95)))
    light("SUN", (0, 0, 9), "#7fd4ff", 3.4, 0.3, aim((0, 0, 0), (0.95, -0.85, -0.4)))
    light("SUN", (0, 0, 9), "#ff9ad2", 2.6, 0.3, aim((0, 0, 0), (-0.95, -0.8, -0.35)))
    return math.radians(elevation)


def grid(columns, rows, frame, px, elevation, draw, feet):
    """Dessine `draw(colonne, ligne)` dans chaque case d'une planche, en une seule image.
    Les modèles sont espacés en profondeur : en projection orthographique cela ne se voit
    pas, et aucun ne fait d'ombre à son voisin."""
    look = Vector((0, math.cos(elevation), -math.sin(elevation)))
    up = Vector((0, math.sin(elevation), math.cos(elevation)))
    b = Builder()
    for row in range(rows):
        for col in range(columns):
            at = Vector(((col + 0.5) * frame[0], 0, 0)) - up * ((row + 1) * frame[1] - feet) + look * 24 * (row * columns + col)
            with b.within(Matrix.Translation(at)):
                draw(b, col, row)
    b.build()
    camera = bpy.data.cameras.new("camera")
    camera.type, camera.sensor_fit, camera.ortho_scale, camera.clip_end = "ORTHO", "HORIZONTAL", columns * frame[0], 1e5
    center = Vector((columns * frame[0] / 2, 0, 0)) - up * (rows * frame[1] / 2)
    scene = bpy.context.scene
    scene.camera = add(camera, "camera", center - look * 60, (math.pi / 2 - elevation, 0, 0))
    scene.render.resolution_x, scene.render.resolution_y = round(columns * frame[0] * px), round(rows * frame[1] * px)


def facing(pose, row):
    """Oriente une pose ; de face et de profil, le visage se lève un peu vers la caméra."""
    yaw, nod, tilt = pose.get("head", (0, 0, 0))
    return {**pose, "yaw": list(YAW.values())[row], "head": (yaw, nod - (0 if row == 1 else 11), tilt)}


def sheet(name, px=128, samples=40):
    reset(samples, "#9fb0dc", 0.6, exposure=0.35, glow=0.4)
    elevation = studio()
    if name == "photon":
        poses = cat_frames()
        draw = lambda b, col, row: cat(b, {**poses[col], "yaw": list(YAW.values())[row]})
    else:
        spec = CAST[name]
        poses = frames(spec)
        draw = lambda b, col, row: person(b, spec, facing(poses[col], row))
    grid(len(poses), 4, FRAME, px, elevation, draw, FEET)
    save("people/%s" % name)


MOODS = ("calme", "content", "inquiet")


def portrait(name, px=480, samples=64):
    """Buste de trois quarts, une image par humeur."""
    spec, size = CAST[name], CAST[name].get("size", 1.0)
    reset(samples, "#7484bc", 0.5, exposure=0.35, glow=0.4)
    light("SUN", (0, 0, 9), "#fff0dc", 2.8, 0.25, aim((0, 0, 0), (0.75, 0.9, -0.7)))
    light("SUN", (0, 0, 9), "#45d0ff", 5.5, 0.2, aim((0, 0, 0), (1.0, -0.55, -0.15)))
    light("SUN", (0, 0, 9), "#ff5fbb", 5.5, 0.2, aim((0, 0, 0), (-1.0, -0.5, -0.1)))
    b = Builder()
    for k, mood in enumerate(MOODS):
        with b.within(move(k * 0.86 * min(size, 1.0), 40 * k, 0)):
            tilt = {"calme": (8, 2, 3), "content": (8, -4, 7), "inquiet": (4, 7, -2)}[mood]
            person(b, spec, {"yaw": -24, "mood": mood, "head": tilt})
    b.build()
    camera = bpy.data.cameras.new("camera")
    camera.type, camera.ortho_scale, camera.sensor_fit, camera.clip_end = "ORTHO", 3 * 0.86 * min(size, 1.0), "HORIZONTAL", 1e4
    top = 1.5 * size
    scene = bpy.context.scene
    tall = 0.9 * min(size, 1.0)
    scene.camera = add(camera, "camera", (0.86 * min(size, 1.0), -30, top - tall / 2 + 0.03), (math.pi / 2, 0, 0))
    scene.render.resolution_x, scene.render.resolution_y = px * 3, round(px * 0.9 / 0.86)
    save("portraits/%s" % name)
