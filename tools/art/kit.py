"""Boîte à outils des images du jeu : scènes 3D construites par script et rendues par Blender (Cycles).

Convention commune à toutes les images vues du dessus : caméra orthographique inclinée à 45°.
Une case de la carte fait 1 unité de large, DEPTH unités de profondeur ; un mur haut de
n cases à l'écran mesure n * TALL unités. Ainsi les cases restent carrées dans l'image.
"""
import math
import os
import random
from contextlib import contextmanager

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ELEV = math.radians(45)
DEPTH = 1 / math.sin(ELEV)
TALL = 1 / math.cos(ELEV)


def rgb(value, gain=1.0):
    """« #rrggbb » (sRGB) vers un triplet linéaire, comme l'attend Blender."""
    value = value.lstrip("#")
    srgb = [int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) * gain for c in srgb]


def rng(*seed):
    return random.Random("/".join(str(s) for s in seed))


# --- Scène -------------------------------------------------------------------

def reset(samples=48, sky="#0b1020", sky_strength=0.35, exposure=0.0, look="AgX - Medium High Contrast", glow=1.0):
    GLOW[0] = glow
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _materials.clear()
    _fonts.clear()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    cycles = scene.cycles
    cycles.device = "CPU"
    cycles.samples = samples
    cycles.use_adaptive_sampling = True
    cycles.adaptive_threshold = 0.03
    cycles.use_denoising = True
    cycles.denoiser = "OPENIMAGEDENOISE"
    cycles.max_bounces = 5
    cycles.diffuse_bounces = 2
    cycles.glossy_bounces = 3
    cycles.transmission_bounces = 4
    cycles.transparent_max_bounces = 8
    cycles.sample_clamp_indirect = 3.0
    cycles.sample_clamp_direct = 12.0
    cycles.caustics_reflective = False
    cycles.caustics_refractive = False
    cycles.use_light_tree = True
    scene.render.use_persistent_data = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = look
    scene.view_settings.exposure = exposure
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.compression = 20
    world = bpy.data.worlds.new("ciel")
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs[0].default_value = (*rgb(sky), 1)
    background.inputs[1].default_value = sky_strength
    return scene


def add(data, name="o", at=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), parent=None):
    obj = bpy.data.objects.new(name, data)
    obj.location = at
    obj.rotation_euler = rot
    obj.scale = (scale,) * 3 if isinstance(scale, (int, float)) else scale
    obj.parent = parent
    bpy.context.scene.collection.objects.link(obj)
    return obj


def light(kind, at, color="#ffffff", power=100.0, size=0.5, rot=(0, 0, 0), parent=None, **extra):
    data = bpy.data.lights.new(kind, kind)
    data.color = rgb(color)
    data.energy = power
    if kind == "AREA":
        data.shape = "RECTANGLE" if isinstance(size, tuple) else "DISK"
        data.size = size[0] if isinstance(size, tuple) else size
        if isinstance(size, tuple):
            data.size_y = size[1]
    elif kind == "SUN":
        data.angle = size
    else:
        data.shadow_soft_size = size
    for key, value in extra.items():
        setattr(data, key, value)
    return add(data, kind, at, rot, parent=parent)


def aim(at, target):
    """Rotation qui tourne une lampe ou une caméra posée en `at` vers `target`."""
    return (Vector(target) - Vector(at)).to_track_quat("-Z", "Y").to_euler()


def top_camera(width, height, px):
    """Caméra du jeu : couvre width × height cases, coin haut gauche en (0, 0)."""
    camera = bpy.data.cameras.new("camera")
    camera.type = "ORTHO"
    camera.sensor_fit = "HORIZONTAL"
    camera.ortho_scale = width
    camera.clip_end = 1000
    look = Vector((0, math.cos(ELEV), -math.sin(ELEV)))
    center = Vector((width / 2, -height / 2 * DEPTH, 0))
    obj = add(camera, "camera", center - look * 200, (math.pi / 2 - ELEV, 0, 0))
    scene = bpy.context.scene
    scene.camera = obj
    scene.render.resolution_x = round(width * px)
    scene.render.resolution_y = round(height * px)
    return obj


def render(path, region=None, transparent=False):
    """Rend l'image entière, ou la seule région (x0, y0, x1, y1) en parts de l'image, y vers le bas."""
    scene = bpy.context.scene
    scene.render.film_transparent = transparent
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scene.render.use_border = region is not None
    scene.render.use_crop_to_border = region is not None
    if region is not None:
        scene.render.border_min_x, scene.render.border_max_x = region[0], region[2]
        scene.render.border_min_y, scene.render.border_max_y = 1 - region[3], 1 - region[1]
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def save(name, transparent=True):
    """Rend l'image de travail build/art/<name>.png ; finish.py en fait l'image du jeu."""
    os.makedirs(os.path.join(ROOT, "build/art"), exist_ok=True)
    open(os.path.join(ROOT, "build/art/.gdignore"), "w").close()  # Godot n'importe pas les images de travail
    render(os.path.join(ROOT, "build/art", name + ".png"), transparent=transparent)


# --- Matières ----------------------------------------------------------------

_materials = {}
GLOW = [1.0]  # force des matières lumineuses ; les planches de sprites la baissent pour garder les teintes


def mat(color="#888888", rough=0.6, metal=0.0, glow=0.0, coat=0.0, sheen=0.0, alpha=1.0, glass=0.0, sss=0.0):
    """Matière unie (Principled). `glow` : lumière émise, de la même couleur."""
    key = (color, rough, metal, glow, coat, sheen, alpha, glass, sss)
    if key in _materials:
        return _materials[key]
    material = bpy.data.materials.new("m")
    material.use_nodes = True
    shader = material.node_tree.nodes["Principled BSDF"]
    values = {"Base Color": (*rgb(color), 1), "Roughness": rough, "Metallic": metal, "Coat Weight": coat,
              "Coat Roughness": 0.08, "Sheen Weight": sheen, "Alpha": alpha, "Transmission Weight": glass,
              "Emission Color": (*rgb(color), 1), "Emission Strength": glow * GLOW[0]}
    if sss:
        values.update({"Subsurface Weight": sss, "Subsurface Radius": (0.12, 0.05, 0.03), "Subsurface Scale": 0.5})
    for field, value in values.items():
        shader.inputs[field].default_value = value
    material.cycles.emission_sampling = "NONE"
    _materials[key] = material
    return material


class Nodes:
    """Écriture compacte d'une matière à nœuds : n("TexNoise", Scale=4) renvoie le nœud créé.
    `_0=…` vise l'entrée n° 0, sinon le nom de l'entrée (les espaces s'écrivent « _ »)."""

    def __init__(self, name):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        self.material.cycles.emission_sampling = "NONE"
        self.tree = self.material.node_tree
        self.shader = self.tree.nodes["Principled BSDF"]

    def __call__(self, kind, _props=None, **inputs):
        node = self.tree.nodes.new("ShaderNode" + kind)
        for key, value in (_props or {}).items():
            setattr(node, key, value)
        for key, value in inputs.items():
            self.link(value, node.inputs[int(key[1:])] if key[0] == "_" else node.inputs[key.replace("_", " ")])
        return node

    def link(self, value, socket):
        if hasattr(value, "outputs"):
            value = value.outputs[0]
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = (*rgb(value), 1) if isinstance(value, str) else value

    def position(self, scale=(1, 1, 1)):
        geometry = self("NewGeometry")
        return self("VectorMath", {"operation": "MULTIPLY"}, _0=geometry.outputs["Position"], _1=scale)

    def ramp(self, value, *stops):
        node = self("ValToRGB", Fac=value)
        elements = node.color_ramp.elements
        while len(elements) < len(stops):
            elements.new(0.5)
        for element, (at, color) in zip(elements, stops):
            element.position = at
            element.color = (*rgb(color), 1) if isinstance(color, str) else (color, color, color, 1)
        return node

    def math(self, operation, a, b=0.0, clamp=False):
        return self("Math", {"operation": operation, "use_clamp": clamp}, _0=a, _1=b)

    def mix(self, factor, a, b, blend="MIX"):
        node = self("Mix", {"data_type": "RGBA", "blend_type": blend})
        self.link(factor, node.inputs[0])
        self.link(a, node.inputs[6])
        self.link(b, node.inputs[7])
        return node.outputs[2]

    def done(self, **inputs):
        for key, value in inputs.items():
            self.link(value, self.shader.inputs[key.replace("_", " ")])
        return self.material


# --- Géométrie ---------------------------------------------------------------

def move(x=0.0, y=0.0, z=0.0):
    return Matrix.Translation((x, y, z))


def turn(axis, degrees):
    return Matrix.Rotation(math.radians(degrees), 4, axis)


def spline(rows, steps):
    """Courbe lisse (Catmull-Rom) qui passe par toutes les lignes de nombres."""
    if steps <= 1 or len(rows) < 3:
        return rows
    out = []
    for i in range(len(rows) - 1):
        a, b, c, d = rows[max(i - 1, 0)], rows[i], rows[i + 1], rows[min(i + 2, len(rows) - 1)]
        for k in range(steps):
            t = k / steps
            out.append(tuple(0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t + (3 * q - p - 3 * r + s) * t ** 3)
                             for p, q, r, s in zip(a, b, c, d)))
    return out + [rows[-1]]

class Builder:
    """Accumule des volumes simples, puis crée un seul objet par matière."""

    def __init__(self):
        self.parts = {}
        self.matrix = Matrix()

    @contextmanager
    def within(self, *steps):
        """Repère local : `with b.within(move(0, 0, 1), turn("X", 20)):`."""
        before = self.matrix
        for step in steps:
            self.matrix = self.matrix @ step
        yield
        self.matrix = before

    def _push(self, material, verts, faces, smooth=False):
        store = self.parts.setdefault((material.name, smooth), ([], []))
        base = len(store[0])
        if self.matrix != Matrix():
            verts = [tuple(self.matrix @ Vector(v)) for v in verts]
        store[0].extend(verts)
        store[1].extend([tuple(base + i for i in face) for face in faces])

    def box(self, material, x0, x1, y0, y1, z0, z1, bevel=0.02):
        """Pavé aux arêtes cassées : l'arête attrape la lumière, le volume se lit."""
        b = max(min(bevel, abs(x1 - x0) / 2.01, abs(y1 - y0) / 2.01, abs(z1 - z0) / 2.01), 0)
        if b == 0:
            v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
            self._push(material, v, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])
            return
        verts, at = [], {}
        for sx in (0, 1):
            for sy in (0, 1):
                for sz in (0, 1):
                    x, y, z = (x1 if sx else x0), (y1 if sy else y0), (z1 if sz else z0)
                    dx, dy, dz = (-b if sx else b), (-b if sy else b), (-b if sz else b)
                    for axis, v in enumerate(((x, y + dy, z + dz), (x + dx, y, z + dz), (x + dx, y + dy, z))):
                        at[sx, sy, sz, axis] = len(verts)
                        verts.append(v)
        faces = []
        for s in (0, 1):
            faces.append((at[s, 0, 0, 0], at[s, 1, 0, 0], at[s, 1, 1, 0], at[s, 0, 1, 0]))
            faces.append((at[0, s, 0, 1], at[0, s, 1, 1], at[1, s, 1, 1], at[1, s, 0, 1]))
            faces.append((at[0, 0, s, 2], at[1, 0, s, 2], at[1, 1, s, 2], at[0, 1, s, 2]))
            for t in (0, 1):
                faces.append((at[s, t, 0, 0], at[s, t, 1, 0], at[s, t, 1, 1], at[s, t, 0, 1]))
                faces.append((at[s, 0, t, 0], at[s, 0, t, 2], at[s, 1, t, 2], at[s, 1, t, 0]))
                faces.append((at[0, s, t, 1], at[1, s, t, 1], at[1, s, t, 2], at[0, s, t, 2]))
                for u in (0, 1):
                    faces.append((at[s, t, u, 0], at[s, t, u, 1], at[s, t, u, 2]))
        self._push(material, verts, faces)

    def quad(self, material, a, b, c, d):
        self._push(material, [a, b, c, d], [(0, 1, 2, 3)])

    def cylinder(self, material, x, y, z0, z1, r0, r1=None, sides=16, smooth=True):
        r1 = r0 if r1 is None else r1
        ring = [(math.cos(math.tau * k / sides), math.sin(math.tau * k / sides)) for k in range(sides)]
        side = [(x + c * r0, y + s * r0, z0) for c, s in ring] + [(x + c * r1, y + s * r1, z1) for c, s in ring]
        self._push(material, side, [(k, (k + 1) % sides, sides + (k + 1) % sides, sides + k) for k in range(sides)], smooth)
        self._push(material, [(x + c * r1, y + s * r1, z1) for c, s in ring], [tuple(range(sides))])

    def tube(self, material, points, radius, sides=6):
        """Câble ou tuyau qui passe par les points donnés."""
        pts = [Vector(p) for p in points]
        verts, faces = [], []
        for k, p in enumerate(pts):
            tangent = (pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]).normalized()
            side = tangent.cross(Vector((0, 0, 1)))
            side = side.normalized() if side.length > 1e-3 else Vector((1, 0, 0))
            up = side.cross(tangent)
            r = radius[k] if isinstance(radius, (list, tuple)) else radius
            for s in range(sides):
                angle = math.tau * s / sides
                verts.append(tuple(p + (side * math.cos(angle) + up * math.sin(angle)) * r))
        for k in range(len(pts) - 1):
            for s in range(sides):
                a, b = k * sides + s, k * sides + (s + 1) % sides
                faces.append((a, b, b + sides, a + sides))
        self._push(material, verts, faces, True)

    def loft(self, material, rings, sides=20, steps=3, arc=(0.0, 1.0), caps=True):
        """Surface lisse enfilée sur des ellipses (x, y, z, rayon x, rayon y).
        `arc` : part du tour gardée, 0 et 1 étant devant (−y)."""
        rows = spline(rings, steps)
        closed = arc == (0.0, 1.0)
        count = sides if closed else sides + 1
        verts = []
        for x, y, z, rx, ry in rows:
            for k in range(count):
                angle = math.tau * (arc[0] + (arc[1] - arc[0]) * k / sides) - math.pi / 2
                verts.append((x + rx * math.cos(angle), y + ry * math.sin(angle), z))
        faces = [(j * count + k, j * count + (k + 1) % count, (j + 1) * count + (k + 1) % count, (j + 1) * count + k)
                 for j in range(len(rows) - 1) for k in range(sides)]
        if caps and closed:
            faces += [tuple(range(count)), tuple(range((len(rows) - 1) * count, len(rows) * count))]
        self._push(material, verts, faces, True)

    def limb(self, material, points, radii, sides=12, steps=5, flat=1.0, side=None):
        """Membre, mèche ou pli : tube lisse, arrondi aux bouts. `flat` aplatit la section."""
        rows = spline([(*p, r) for p, r in zip(points, radii)], steps)
        pts, rs = [Vector(row[:3]) for row in rows], [row[3] for row in rows]
        for end, towards in ((0, 1), (-1, -2)):  # bouts ronds
            tip = (pts[end] - pts[towards]).normalized()
            extra = [(pts[end] + tip * rs[end] * k, rs[end] * q) for k, q in ((0.55, 0.8), (0.9, 0.42), (1.0, 0.02))]
            if end == 0:
                pts, rs = [p for p, _ in reversed(extra)] + pts, [r for _, r in reversed(extra)] + rs
            else:
                pts, rs = pts + [p for p, _ in extra], rs + [r for _, r in extra]
        verts, across = [], Vector(side) if side else None
        for k, p in enumerate(pts):
            tangent = (pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]).normalized()
            if across is None:
                across = tangent.orthogonal()
            across = (across - tangent * across.dot(tangent)).normalized()
            up = across.cross(tangent)
            verts += [tuple(p + (across * math.cos(math.tau * s / sides) + up * flat * math.sin(math.tau * s / sides)) * rs[k]) for s in range(sides)]
        faces = [(k * sides + s, k * sides + (s + 1) % sides, (k + 1) * sides + (s + 1) % sides, (k + 1) * sides + s)
                 for k in range(len(pts) - 1) for s in range(sides)]
        self._push(material, verts, faces, True)

    def sphere(self, material, x, y, z, r, rings=8, sides=12, squash=(1, 1, 1)):
        verts, faces = [], []
        for j in range(rings + 1):
            phi = math.pi * j / rings
            for k in range(sides):
                theta = math.tau * k / sides
                verts.append((x + r * squash[0] * math.sin(phi) * math.cos(theta),
                              y + r * squash[1] * math.sin(phi) * math.sin(theta), z + r * squash[2] * math.cos(phi)))
        for j in range(rings):
            for k in range(sides):
                a, b = j * sides + k, j * sides + (k + 1) % sides
                faces.append((a, a + sides, b + sides, b))
        self._push(material, verts, faces, True)

    def build(self, parent=None):
        objects = []
        for (name, smooth), (verts, faces) in self.parts.items():
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(verts, [], faces)
            work = bmesh.new()
            work.from_mesh(mesh)
            bmesh.ops.recalc_face_normals(work, faces=work.faces)
            work.to_mesh(mesh)
            work.free()
            mesh.materials.append(bpy.data.materials[name])
            if smooth:
                mesh.shade_smooth()
            objects.append(add(mesh, name, parent=parent))
        self.parts = {}
        return objects


_fonts = {}


def text(body, material, size=0.5, at=(0, 0, 0), rot=(math.pi / 2, 0, 0), depth=0.02, align="CENTER", font="ChakraPetch-Bold.ttf", parent=None):
    """Texte en volume (enseigne, panneau), debout face à la caméra par défaut."""
    if font not in _fonts:
        _fonts[font] = bpy.data.fonts.load(os.path.join(ROOT, "tools/art", font))
    curve = bpy.data.curves.new("texte", "FONT")
    curve.body = body
    curve.font = _fonts[font]
    curve.size = size
    curve.extrude = depth
    curve.align_x = align
    curve.align_y = "CENTER"
    curve.materials.append(material)
    return add(curve, "texte", at, rot, parent=parent)
