"""Transforme les rendus de build/art/ en images du jeu (assets/, WebP) : halo des lumières, cartes découpées.

python3 tools/art/finish.py [people enemies hero portraits props trees icons avatar effects pictures logo app_icon maps:quai …]   # tout par défaut
"""
import glob
import math
import os
import re
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SOURCE, TARGET = os.path.join(ROOT, "build/art"), os.path.join(ROOT, "assets")
CELL, CHUNK, LAP, MARGIN = 96, 16, 0.5, 6  # contrat avec maps.py (PX, CHUNK, LAP, MARGIN) et engine/world/map_view.gd
PEOPLE = (160, 216)  # une image de personnage (engine/world/actor.gd)


def halo(image, amount, threshold, radii):
    """Lumière qui déborde des parties vives ; sur une image détourée, elle déborde aussi du contour."""
    a = np.asarray(image.convert("RGBA"), np.float32) / 255
    alpha = a[..., 3:]
    color = a[..., :3] * alpha
    bright = np.clip((color.max(2, keepdims=True) - threshold) / (1 - threshold), 0, 1) ** 1.3 * color
    layer = Image.fromarray((bright * 255).astype("uint8"))
    glow = np.zeros_like(color)
    for radius, weight in radii:
        glow += np.asarray(layer.filter(ImageFilter.GaussianBlur(radius)), np.float32) / 255 * weight
    glow = np.clip(glow * amount, 0, 1)
    color = 1 - (1 - color) * (1 - glow)
    alpha = np.maximum(alpha, glow.max(2, keepdims=True))
    out = np.concatenate([np.where(alpha > 0, color / np.maximum(alpha, 1e-4), 0), alpha], 2)
    return Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype("uint8"))


def sheet(path, out, size):
    """Planche d'images : chaque image a son halo, qui s'éteint avant le bord."""
    image = Image.open(path).convert("RGBA")
    w, h = size or (image.width, image.height)
    ramp = [np.clip(np.minimum(np.arange(n) + 0.5, n - np.arange(n) - 0.5) / 6, 0, 1) for n in (w, h)]
    edge = np.outer(ramp[1], ramp[0])[..., None]
    done = Image.new("RGBA", image.size)
    for y in range(0, image.height, h):
        for x in range(0, image.width, w):
            box = (x, y, x + w, y + h)
            raw = np.asarray(image.crop(box), np.float32).copy()
            if raw[0, :, 3].any():  # un bras venu du plafond se perd dans le noir
                raw[..., 3] *= np.clip(np.arange(h) / (0.18 * h), 0, 1)[:, None]
            lit = np.asarray(halo(Image.fromarray(raw.astype("uint8")), 0.75, 0.62, ((2, .5), (6, .35), (14, .3))), np.float32).copy()
            lit[..., 3:] = np.maximum(raw[..., 3:], lit[..., 3:] * edge)
            done.paste(Image.fromarray(lit.astype("uint8")), box)
    save(done, out, 90)


def save(image, name, quality):
    path = os.path.join(TARGET, name + ".webp")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    image.save(path, quality=quality, alpha_quality=80, method=4)
    print("%-32s %9s %6d Ko" % (name, "%dx%d" % image.size, os.path.getsize(path) // 1024))


def sheets(folder, size=None):
    for path in sorted(glob.glob(os.path.join(SOURCE, folder, "*.png"))):
        name = os.path.splitext(os.path.basename(path))[0]
        sheet(path, "%s/%s" % (folder, name), size(path) if callable(size) else size)


def square(path):
    """Images carrées côte à côte."""
    height = Image.open(path).height
    return (height, height)


def city(name):
    """Assemble les morceaux d'une carte en fondant leurs bords, puis la redécoupe avec son halo ; plan du menu."""
    lap = int(LAP * CELL)
    pieces = {}
    for path in glob.glob(os.path.join(SOURCE, "maps", name, "*.png")):
        cx, cy = os.path.splitext(os.path.basename(path))[0].split("_")
        pieces[int(cx), int(cy)] = Image.open(path)
    columns, rows = max(x for x, _ in pieces) + 1, max(y for _, y in pieces) + 1
    width = (columns - 1) * CHUNK * CELL + pieces[columns - 1, 0].width - 2 * lap
    height = (rows - 1) * CHUNK * CELL + pieces[0, rows - 1].height - 2 * lap
    whole = Image.new("RGB", (width, height))
    for (cx, cy), piece in sorted(pieces.items(), key=lambda p: p[0][::-1]):
        fade = [np.ones(n, np.float32) for n in piece.size]
        for axis, index in enumerate((cx, cy)):
            if index:
                fade[axis][:2 * lap] = np.linspace(0, 1, 2 * lap)
        mask = Image.fromarray((np.outer(fade[1], fade[0]) * 255).astype("uint8"))
        whole.paste(piece.convert("RGB"), (cx * CHUNK * CELL - lap, cy * CHUNK * CELL - lap), mask)
    margin, size = 3 * CELL, CHUNK * CELL
    for cy in range(rows):
        for cx in range(columns):
            x, y = cx * size, cy * size
            box = (max(x - margin, 0), max(y - margin, 0), min(x + size + margin, width), min(y + size + margin, height))
            lit = halo(whole.crop(box), 0.85, 0.55, ((4, .5), (14, .35), (40, .28), (90, .2)))
            inner = (x - box[0], y - box[1], min(x + size, width) - box[0], min(y + size, height) - box[1])
            pieces[cx, cy] = lit.crop(inner).convert("RGB")
            save(pieces[cx, cy], "maps/%s/%d_%d" % (name, cx, cy), 86)
    for (cx, cy), piece in pieces.items():
        whole.paste(piece, (cx * size, cy * size))
    plan = whole.crop((0, MARGIN * CELL, width, height - MARGIN * CELL))
    save(plan.resize((plan.width // 6, plan.height // 6), Image.LANCZOS), "maps/" + name, 86)


def icons():
    """Découpe la planche des objets, dans l'ordre de icons.py."""
    board = ImageEnhance.Color(Image.open(os.path.join(SOURCE, "icons.png"))).enhance(1.25)
    source = open(os.path.join(ROOT, "tools/art/icons.py"), encoding="utf-8").read()
    names = re.findall(r'"(\w+)": ', source[source.index("ICONS = {"):source.index("COLUMNS = ")])
    size = board.width // 7
    for k, name in enumerate(names):
        x, y = k % 7 * size, k // 7 * size
        item = board.crop((x, y, x + size, y + size))
        item = item.crop(item.getchannel("A").point(lambda a: a > 24 and 255).getbbox())
        scale = 144 / max(item.size)
        item = item.resize((round(item.width * scale), round(item.height * scale)), Image.LANCZOS)
        square = Image.new("RGBA", (160, 160))
        square.paste(item, ((160 - item.width) // 2, (160 - item.height) // 2))
        save(halo(square, 0.5, 0.7, ((2, .5), (6, .35), (12, .3))), "icons/" + name, 90)


def avatar():
    """Médaillon du héros pour le HUD : le visage de son portrait dans un disque."""
    face = Image.open(os.path.join(ROOT, "assets/portraits/kael.webp")).convert("RGBA").crop((92, 48, 388, 344))
    size = face.width
    y, x = np.mgrid[-1:1:size * 1j, -1:1:size * 1j]
    far = np.hypot(x, y)
    disc = Image.fromarray((np.clip((1 - far) * size / 2, 0, 1) * 255).astype("uint8"))
    shade = np.stack([np.interp(y, (-1, 1), ends) for ends in ((74, 24), (92, 30), (150, 58))], -1).astype("uint8")
    medal = Image.composite(Image.fromarray(shade).convert("RGBA"), Image.new("RGBA", (size, size)), disc)
    medal.alpha_composite(Image.composite(face, Image.new("RGBA", (size, size)), disc))
    ring = Image.fromarray((np.clip(1.5 - np.abs(far - 0.965) * size / 7, 0, 1) * 255).astype("uint8"))
    medal.paste(Image.new("RGBA", (size, size), (255, 200, 110, 255)), mask=ring)
    save(medal.resize((160, 160), Image.LANCZOS), "icons/kael", 92)


def effects():
    """Éclats de combat, en blanc : éclat, onde, griffes, arcs électriques, soin, bulles (battle_screen.gd › VFX)."""
    size, count = 256, 6
    y, x = np.mgrid[-1:1:size * 1j, -1:1:size * 1j].astype(np.float32)
    far, angle = np.hypot(x, y), np.arctan2(y, x)
    fade = np.clip((1 - far) / 0.25, 0, 1)
    rng = np.random.default_rng(7)
    out = []
    rays = np.abs(np.cos(angle * 2)) ** 40 + 0.6 * np.abs(np.cos(angle * 2 + math.pi / 2)) ** 60 + 0.25 * np.abs(np.cos(angle * 5 + 0.7)) ** 30
    out.append((np.exp(-(far * 5) ** 2) * 1.6 + np.exp(-far * 5) * 0.7 + rays * np.exp(-far * 2.6) * (0.06 / (far + 0.06) + 0.5)) * fade)
    out.append(np.exp(-((far - 0.74) / 0.035) ** 2) + np.exp(-((far - 0.7) / 0.13) ** 2) * 0.35)
    claws = np.zeros_like(x)
    for shift in (-0.34, 0.0, 0.34):
        u, v = (x + y) / math.sqrt(2), (x - y) / math.sqrt(2) - shift + 0.16 * ((x + y) / math.sqrt(2)) ** 2
        width = 0.055 * np.clip(1 - (u / 0.82) ** 2, 0, 1)
        claws += (np.exp(-(v / np.maximum(width, 1e-3)) ** 2) + 0.35 * np.exp(-(v / np.maximum(width * 3, 1e-3)) ** 2)) * (width > 0.002)
    out.append(claws)
    def strokes(draw, blur):
        image = Image.new("L", (size * 2, size * 2))
        draw(ImageDraw.Draw(image))
        image = image.resize((size, size), Image.LANCZOS)
        return sum(np.asarray(image.filter(ImageFilter.GaussianBlur(r)), np.float32) / 255 * w for r, w in ((0, 1), (blur, 0.9), (blur * 3, 0.8)))
    def arcs(pen):
        for k in range(7):
            a, at = math.tau * k / 7 + rng.uniform(-0.2, 0.2), [size, size]
            points = [tuple(at)]
            for step in range(1, 7):
                r, wobble = step / 6 * size * 0.86, rng.uniform(-0.22, 0.22)
                points.append((size + math.cos(a + wobble) * r, size + math.sin(a + wobble) * r))
            pen.line(points, fill=255, width=7, joint="curve")
    out.append(strokes(arcs, 3) + np.exp(-(far * 4) ** 2))
    def crosses(pen):
        for cx, cy, r in ((0.5, 0.48, 0.17), (0.25, 0.66, 0.09), (0.74, 0.7, 0.1), (0.3, 0.3, 0.07), (0.72, 0.27, 0.08)):
            cx, cy, r, w = cx * size * 2, cy * size * 2, r * size * 2, r * size * 0.62
            pen.rounded_rectangle((cx - w / 2, cy - r, cx + w / 2, cy + r), w / 3, fill=255)
            pen.rounded_rectangle((cx - r, cy - w / 2, cx + r, cy + w / 2), w / 3, fill=255)
    out.append(strokes(crosses, 4) * 0.9)
    def bubbles(pen):
        for _ in range(16):
            r, a = rng.uniform(10, 46), rng.uniform(0, math.tau)
            cx, cy = (size + math.cos(a) * rng.uniform(0, 190), size + math.sin(a) * rng.uniform(0, 190))
            pen.ellipse((cx - r, cy - r, cx + r, cy + r), outline=255, width=6)
            pen.ellipse((cx - r * 0.5, cy - r * 0.55, cx - r * 0.15, cy - r * 0.2), fill=255)
    out.append(strokes(bubbles, 3))
    edge = np.clip((1 - np.maximum(np.abs(x), np.abs(y))) / 0.08, 0, 1)
    alpha = np.concatenate([np.clip(image * edge, 0, 1) for image in out], 1)
    save(Image.merge("RGBA", [Image.new("L", (size * count, size), 255)] * 3 + [Image.fromarray((alpha * 255).astype("uint8"))]), "vfx", 90)


def logo():
    """Titre du jeu : une cassure traverse les lettres et la lumière passe par la fente."""
    w, h = 1600, 660
    letters, ink = Image.new("L", (w, h)), np.zeros((h, w, 3), np.float32)
    for word, top, tall, colors in (("AUBE", 44, 344, ((255, 255, 255), (255, 226, 178))), ("FRACTURÉE", 452, 138, ((255, 222, 165), (255, 178, 74)))):
        font = ImageFont.truetype(os.path.join(ROOT, "assets/fonts/Manrope.ttf"), round(tall / 0.72))
        font.set_variation_by_axes([800])
        boxes = [font.getbbox(c, anchor="ls") for c in word]
        gap = (w - 120 - sum(box[2] - box[0] for box in boxes)) / (len(word) - 1)
        x = 60.0
        for c, box in zip(word, boxes):
            ImageDraw.Draw(letters).text((x - box[0], top + tall), c, 255, font, anchor="ls")
            x += box[2] - box[0] + gap
        ink[top - 44:top + tall + 24] = np.stack([np.interp(np.arange(-44, tall + 24), (0, tall), ends) for ends in zip(*colors)], -1)[:, None]
    path = [(700, 0), (748, 96), (706, 190), (792, 330), (752, 430), (838, 540), (812, 660)]
    ys, xs = np.mgrid[0:h, 0:w]
    side = xs - np.interp(ys, [p[1] for p in path], [p[0] for p in path])
    fill = np.zeros((h, w), np.float32)
    for sign, shift in ((-1, (-5, 9)), (1, (5, -9))):  # les deux moitiés ont glissé
        half = np.roll(np.asarray(letters, np.float32), shift, (1, 0)) / 255
        fill = np.maximum(fill, half * np.clip(side * sign - 5, 0, 1))
    image = Image.fromarray(np.dstack([ink, fill * 255]).astype("uint8"))
    line = Image.new("L", (w, h))
    ImageDraw.Draw(line).line(path, 255, 7, "curve")
    fade = np.interp(np.arange(h), (0, 90, h - 90, h), (0, 1, 1, 0))[:, None]  # la fente s'éteint aux deux bouts
    spark = np.zeros((h, w), np.float32)
    for radius, weight in ((1, 1.0), (7, 1.1), (24, 1.3), (70, 1.6)):
        spark += np.asarray(line.filter(ImageFilter.GaussianBlur(radius)), np.float32) / 255 * weight * fade
    out = Image.new("RGBA", (w, h))
    shade = Image.fromarray((fill * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(26)).point(lambda a: a * 0.6)
    out.paste((8, 12, 26, 255), mask=shade)
    out.alpha_composite(image)
    glow = np.dstack([np.full((h, w, 3), (255, 176, 74), np.float32), np.clip(spark, 0, 1) * 255])
    glow[..., :3] += np.clip(spark[..., None] - 0.9, 0, 1) * (0, 70, 170)
    out.alpha_composite(Image.fromarray(np.clip(glow, 0, 255).astype("uint8")))
    save(out.resize((1200, round(h * 0.75)), Image.LANCZOS), "pictures/logo", 92)


def app_icon():
    """Icônes de l'application : calques Android, lanceur et bureau, tirés du même rendu."""
    art = halo(Image.open(os.path.join(SOURCE, "icon.png")), 0.5, 0.6, ((6, .5), (20, .35), (60, .3)))
    # La cassure : un vide en éclair, bordé de lumière. Soleil du rendu : centre (0.5, 0.437), rayon 0.187.
    path = ((0.34, -1.2, 0.02), (0.3, -0.62, 0.1), (-0.14, -0.2, 0.12), (0.2, 0.08, 0.13), (-0.24, 0.56, 0.1), (-0.2, 1.2, 0.02))
    sides = [[((0.5 + (x + side * half) * 0.187) * art.width, (0.437 + y * 0.187) * art.width) for x, y, half in path] for side in (-1, 1)]
    gap = Image.new("L", art.size)
    ImageDraw.Draw(gap).polygon(sides[0] + sides[1][::-1], 255)
    gap = gap.filter(ImageFilter.GaussianBlur(art.width / 1000))
    rim = gap.filter(ImageFilter.GaussianBlur(art.width / 130)).point(lambda a: min(255, a * 4))
    art.paste((255, 250, 226, 255), mask=ImageChops.multiply(rim, art.getchannel("A")))
    art.putalpha(ImageChops.multiply(art.getchannel("A"), ImageChops.invert(gap)))
    y, x = np.mgrid[-1:1:432j, -1:1:432j]
    warm = np.clip(1 - np.hypot(x, y) / 0.95, 0, 1)[..., None] ** 1.6
    night = np.stack([np.interp(y, (-1, 1), ends) for ends in ((44, 12), (40, 14), (104, 44))], -1)
    back = Image.fromarray(np.clip(night + warm * (150, 62, 20), 0, 255).astype("uint8")).convert("RGBA")
    front = art.resize((432, 432), Image.LANCZOS)
    alpha = np.asarray(front, np.float32)
    mono = Image.new("RGBA", front.size, (255, 255, 255, 0))
    mono.putalpha(Image.fromarray((alpha[..., 3] * np.clip(alpha[..., :3].mean(2) / 190, 0.35, 1)).astype("uint8")))
    android, desktop = os.path.join(ROOT, "packaging/android"), os.path.join(ROOT, "packaging/rpm/aube-fracturee.png")
    for name, image in (("background", back.convert("RGB")), ("foreground", front), ("monochrome", mono)):
        image.save(os.path.join(android, "ic_launcher_%s.png" % name), optimize=True)
    whole = back.resize((1024, 1024), Image.LANCZOS)
    whole.alpha_composite(art.resize((1024, 1024), Image.LANCZOS))
    whole = whole.crop((132, 132, 892, 892)).resize((512, 512), Image.LANCZOS)  # sans la marge des calques
    mask = Image.new("L", (1024, 1024))
    ImageDraw.Draw(mask).rounded_rectangle((16, 16, 1007, 1007), 230, 255)
    tile = Image.new("RGBA", (512, 512))
    tile.paste(whole, mask=mask.resize((512, 512), Image.LANCZOS))
    for path, side in ((os.path.join(ROOT, "icon.png"), 512), (desktop, 256), (os.path.join(android, "ic_launcher.png"), 192)):
        tile.resize((side, side), Image.LANCZOS).save(path, optimize=True)


def pictures():
    """Images pleines : décors de combat, écran titre, scènes de l'histoire."""
    for path in sorted(glob.glob(os.path.join(SOURCE, "battle", "*.png")) + glob.glob(os.path.join(SOURCE, "pictures", "*.png"))):
        image = Image.open(path)
        lit = halo(image, 0.8, 0.55, ((4, .5), (14, .35), (44, .28), (110, .2)))
        save(lit if image.mode == "RGBA" else lit.convert("RGB"), os.path.splitext(os.path.relpath(path, SOURCE))[0], 88)


JOBS = {
    "people": lambda: sheets("people", PEOPLE),
    "enemies": lambda: sheets("enemies", square),
    "hero": lambda: sheet(os.path.join(SOURCE, "hero_battle.png"), "hero_battle", (384, 384)),
    "portraits": lambda: sheets("portraits", (480, 502)),
    "props": lambda: sheets("props"),
    "trees": lambda: sheets("maps", (2 * CELL, 3 * CELL)),
    "icons": icons,
    "avatar": avatar,
    "effects": effects,
    "pictures": pictures,
    "logo": logo,
    "app_icon": app_icon,
}

if __name__ == "__main__":
    for job in sys.argv[1:] or [*JOBS, *("maps:" + os.path.basename(p) for p in glob.glob(SOURCE + "/maps/*") if os.path.isdir(p))]:
        kind, _, only = job.partition(":")
        city(only) if kind == "maps" else JOBS[kind]()
