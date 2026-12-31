"""Feuilles de personnages : Kael (exploration et combat) et les 19 PNJ de Port-Brumaire.

Les formes sont des grilles de caractères : chaque lettre est un ton d'une rampe de cinq, du plus sombre au plus clair
(0-4 cheveux, 5-9 néon, a-e et f-j vêtements, k-o cuir ou objet, p-t peau, u-y chaussures, A-E jambes, F-J métal)
ou une encre isolée (X trait, W blanc, M bouche ouverte, Y iris, S lacet). Bras et jambes sont calculés pour animer la marche.
"""

import math
import os

from PIL import Image

from art_common import (
    CORAL, CYAN, GOLD, GREEN, INK, MAGENTA, RED, SKIN_DARK, SKIN_LIGHT, SKIN_MEDIUM, STEEL, VIOLET, WHITE,
    add_outline, draw_line_px, fill_ellipse, glow_on_empty, lerp_color, put_px, ramp, rgba, strip, tint_near,
)

HERE = os.path.dirname(os.path.abspath(__file__))

FW, FH = 32, 44
FRONT, BACK, LEFT, RIGHT = range(4)

# Par colonne de la feuille : abaissement du buste et temps de marche (0 et 2 : contacts, 1 et 3 : passages).
BOB = (0, 1, 0, 1, 0, 1, 0, 0)
BEAT = (None, None, None, 0, 1, 2, 3, None)
BLINK, GESTURE = 2, 7


def grid_rows(text: str) -> list[str]:
    """Lignes d'une grille dessinée caractère par caractère."""
    rows = text.split()
    assert len({len(row) for row in rows}) == 1, f"grille irrégulière : {rows[0]}"
    return rows


def tones(line: str, base: str) -> str:
    """Traduit les chiffres 0-4 d'une ligne dans la rampe qui commence à la lettre `base`."""
    return "".join(chr(ord(base) + int(ch)) if ch.isdigit() else ch for ch in line)


def skin(base) -> list:
    """Cinq tons de peau tirés d'une rampe partagée : un pli indigo et un reflet en plus."""
    return [lerp_color(base[0], INK, 0.38), *base, lerp_color(base[2], WHITE, 0.42)]


class Puppet:
    """Une image en construction ; la vue de droite se dessine comme celle de gauche puis se retourne."""

    def __init__(self, look: dict, view: int, frame: int, size=(FW, FH)):
        self.look, self.view, self.frame, self.size = look, view, frame, size
        self.beat, self.bob = BEAT[frame], BOB[frame]
        self.ink = look.get("ink", INK)
        self.img = self.blank()
        self.hands = {}  # bras gauche ? -> centre de la main, pour les objets tenus
        self.glows = []  # (x, y, rayon, couleur, opacité) posés après le contour
        self.pal = {"X": rgba("#1a1226"), "W": WHITE, "M": rgba("#7a2434"), **look.get("inks", {})}
        for first, colors in look["ramps"].items():
            self.pal.update({chr(ord(first) + i): c for i, c in enumerate(colors)})
        self.pal.setdefault("S", self.pal["v"])  # lacet : discret sauf couleur choisie

    def blank(self):
        """Calque vide de la taille de l'image."""
        return Image.new("RGBA", self.size, (0, 0, 0, 0))

    def grid(self, lines, x, y, base="", lean=0, start=0):
        """Calque d'une grille ; `base` envoie les chiffres dans une autre rampe, `lean` décale peu à peu le bas."""
        out = self.blank()
        for i, line in enumerate(lines):
            dx = round(lean * max(0, i - start + 1) / max(1, len(lines) - start))
            for j, ch in enumerate(tones(line, base) if base else line):
                if ch != ".":
                    put_px(out, x + j + dx, y + i, self.pal[ch])
        return out

    def limb(self, pts, w0, w1, base, band=None, cut=1.1, bare=""):
        """Calque d'un membre arrondi le long d'une ligne brisée ; après `cut` (0-1) la rampe `bare` prend le relais."""
        out = self.blank()
        n = len(pts) - 1
        reach = max(w0, w1)
        xs, ys = zip(*pts)
        for y in range(max(0, int(min(ys) - reach)), min(out.height, int(max(ys) + reach) + 1)):
            for x in range(max(0, int(min(xs) - reach)), min(out.width, int(max(xs) + reach) + 1)):
                best = None
                for i in range(n):
                    (ax, ay), (bx, by) = pts[i], pts[i + 1]
                    dx, dy = bx - ax, by - ay
                    t = max(0.0, min(1.0, ((x + 0.5 - ax) * dx + (y + 0.5 - ay) * dy) / (dx * dx + dy * dy or 1)))
                    ex, ey = x + 0.5 - ax - dx * t, y + 0.5 - ay - dy * t
                    s = (i + t) / n
                    r = (w0 + (w1 - w0) * s) / 2
                    d = math.hypot(ex, ey) - r
                    if best is None or d < best[0]:
                        best = (d, -(ex * 0.8 + ey * 0.5) / r, s)
                if best[0] <= 0:
                    light = best[1]
                    tone = 2 + (light > 0.35) + (light > 0.8) - (light < -0.2) - (light < -0.75)
                    cloth = base if best[2] < cut else bare
                    if band and abs(best[2] - band[0] / 9) < 0.07:
                        cloth, tone = band[1], max(2, tone)
                    out.putpixel((x, y), self.pal[chr(ord(cloth) + tone)])
        return out

    def put(self, part, dy=0, dim=0.0, shadow=0.55, line=None):
        """Pose un calque : ombre portée d'un pixel dessous, ou contour `line` quand les deux matières se confondent."""
        if dy:
            moved = self.blank()
            moved.paste(part, (0, dy))
            part = moved
        p, b = part.load(), self.img.load()
        for y in range(part.height):
            for x in range(part.width):
                if p[x, y][3] > 0:
                    if dim:
                        p[x, y] = (*lerp_color(p[x, y], self.ink, dim)[:3], p[x, y][3])
                    continue
                if b[x, y][3] < 128:
                    continue
                after = (x > 0 and p[x - 1, y][3] > 128) or (y > 0 and p[x, y - 1][3] > 128)
                if line and (after or (x < part.width - 1 and p[x + 1, y][3] > 128)):
                    b[x, y] = self.pal[line]
                elif after:
                    b[x, y] = lerp_color(b[x, y], self.ink, shadow)
        self.img.alpha_composite(part)

    def draw(self, lines, x, y, base="", **how):
        """Grille posée directement sur le personnage."""
        self.put(self.grid(lines, x, y, base), **how)

    def hook(self, stage):
        """Dessin propre au personnage à cette étape, s'il en a un."""
        if stage in self.look:
            self.look[stage](self)


# ---------------------------------------------------------------- Jambes et bras communs

SHOE_FRONT = {
    "plant": grid_rows(".110. 22S10 33221 11110"),
    "fwd": grid_rows(".110. 22S10 33221 34332 11110"),
    "rear": grid_rows(".11. 2210 1100"),
    "sole": grid_rows(".110 2210 4332 3221"),
}
SHOE_SIDE = {
    "flat": grid_rows("..110. .22S10 333221 111110"),
    "heel": grid_rows("3..110 332S10 .22221 ..1110"),
    "toe": grid_rows("...110 ..22S1 .33210 3310.."),
    "lift": grid_rows("...110 ..22S0 332210 .110.."),
}
# Profil, en fraction de la longueur de jambe : genou, cheville, pied, hauteur du pied au-dessus du sol.
STRIDE = {
    "stand": ((-0.03, 0.55), (0.0, 1.0), "flat", 0),
    "fwd": ((-0.36, 0.49), (-0.55, 0.89), "heel", 0),
    "rear": ((0.18, 0.53), (0.58, 0.84), "toe", 0),
    "swing": ((-0.2, 0.49), (0.29, 0.73), "lift", 2),
}
# Par temps de marche : (jambe proche, jambe lointaine).
STEPS = {None: ("stand", "stand"), 0: ("fwd", "rear"), 1: ("stand", "swing"), 2: ("rear", "fwd"), 3: ("swing", "stand")}
# Bras de profil : coude et poignet relatifs à l'épaule, par temps de marche.
ARM_SWING = {
    None: ((0.4, 4.4), (-0.8, 8.0)),
    0: ((2.2, 3.8), (4.2, 7.0)),
    1: ((1.0, 4.4), (0.6, 8.0)),
    2: ((-0.8, 4.4), (-4.6, 6.4)),
    3: ((0.0, 4.4), (-1.6, 8.0)),
}
OPPOSITE = {None: None, 0: 2, 1: 3, 2: 0, 3: 1}


def leg_front(p, x, kind, lift):
    """Une jambe de face ou de dos, chaussure comprise ; une jambe fine perd une colonne."""
    look, shoe = p.look, SHOE_FRONT[kind]
    slim = look.get("slim", False)
    if slim:
        shoe = [row[:2] + row[3:] for row in shoe]
    top = 41 - lift - len(shoe)
    out = p.blank()
    for y in range(look["hip"], top + 1):
        booted = y > top - look.get("boot", 0)
        out.alpha_composite(p.grid(["321" if slim else "3210"], x, y, "u" if booted else "A"))
    out.alpha_composite(p.grid(shoe, x - (x < 16 and kind in ("plant", "fwd")), top, "u"))
    return out


def legs_front(p):
    """Le pied avancé grandit vers nous, le pied arrière se lève ; de dos c'est l'inverse, semelle visible."""
    back = p.view == BACK
    for side, x in ((1, 17), (-1, 12 if p.look.get("slim") else 11)):
        kind, lift, dim, dx = "plant", 0, 0.0, 0
        if p.beat in (0, 2):
            leading = (p.beat == 0) == (side < 0)
            if leading:
                kind, lift, dim = ("plant", 2, 0.35) if back else ("fwd", 0, 0.0)
            else:
                kind, lift, dim = ("sole", 0, 0.0) if back else ("rear", 3, 0.35)
        elif p.beat in (1, 3):
            planted = (p.beat == 1) == (side < 0)
            lift, dim, dx = (0, 0.0, -side) if planted else (2, 0.2, 0)
        p.put(leg_front(p, x + dx, kind, min(lift, p.look.get("tread", 3))), dim=dim)


def leg_side(p, state, hx):
    """Une jambe de profil dans un état du cycle (voir STRIDE), hanche en `hx`."""
    knee, ankle, shoe, lift = STRIDE[state]
    hip = p.look["hip"]
    n = 38 - hip
    ax = hx + ankle[0] * n
    pts = [(hx, hip), (hx + knee[0] * n, hip + knee[1] * n), (ax, hip + ankle[1] * n)]
    thin = 0.8 if p.look.get("slim") else 0.0
    out = p.limb(pts, 4.6 - thin, 3.8 - thin, "A")
    boot = p.look.get("boot", 0)
    if boot:
        t = 1 - boot / (n * 0.5)
        shin = (pts[1][0] + (ax - pts[1][0]) * t, pts[1][1] + (pts[2][1] - pts[1][1]) * t)
        out.alpha_composite(p.limb([shin, pts[2]], 4.4 - thin, 4.2 - thin, "u"))
    out.alpha_composite(p.grid(SHOE_SIDE[shoe], round(ax) - 4, 37 - lift, "u"))
    return out


def legs_side(p):
    """Les deux jambes de profil, la plus lointaine assombrie."""
    near, far = STEPS[p.beat]
    p.put(leg_side(p, far, 15.2 if p.beat is None else 16.0), dim=0.35)
    p.put(leg_side(p, near, 16.6))


def of_arm(p, key, default, left):
    """Réglage d'un bras : une valeur pour les deux, ou un couple (bras droit, bras gauche)."""
    value = p.look.get(key, default)
    return value[left] if isinstance(value, tuple) else value


def arm_front(p, side, swing):
    """Un bras de face ou de dos : avancé (+1) il s'allonge vers le centre, reculé (-1) il raccourcit."""
    look, back = p.look, p.view == BACK
    left = (side > 0) != back
    sleeve, bare, cut = of_arm(p, "sleeve", "a", left), of_arm(p, "bare", "p", left), of_arm(p, "cut", 99, left)
    top, high, mid, low, lit = (".33", "432", "332", "321", "332") if side < 0 else ("21.", "211", "211", "210", "221")
    lines = [top] + [high if i < 4 else mid if i == 4 else low for i in range(2, look.get("arm", 8))]
    lines = [tones(line, sleeve if i < cut else bare) for i, line in enumerate(lines, 1)]
    band = of_arm(p, "band", None, left)
    if band:
        lines[band[0] - 1] = tones(lit, band[1])
    if look.get("broad"):
        lines = [r[:2] + r[1:] for r in lines]
    if swing > 0:
        lines.insert(2, lines[2])
    elif swing < 0:
        del lines[1]
    reach = look.get("elbows", (9, 9))[back]
    x = 16 - reach if side < 0 else 16 + reach - len(lines[0])
    x -= side if swing > 0 and not back else 0
    y = look["shoulder"] + 2
    out = p.grid(lines, x, y)
    hand = (("322", ".2.") if back else ("332", "23.")) if side < 0 else (("221", ".1.") if back else ("321", ".21"))
    y += len(lines)
    out.alpha_composite(p.grid(hand, x, y, of_arm(p, "glove", "p", left)))
    p.hands[left] = (x + 1, y + 1 + p.bob)
    return out


def waving_arm(p) -> bool:
    """Le bras qui salue : le droit (False), sauf s'il porte déjà quelque chose."""
    return p.look.get("busy") == "right"


def bent_arm(p, left):
    """Avant-bras replié devant le buste pour tenir un objet ; la main est notée pour le poser."""
    y = p.look["shoulder"] + 1.8
    if p.view == FRONT:
        side = 1 if left else -1
        pts, hand = [(16 + side * 7.5, y), (16 + side * 7.6, y + 5), (16 + side * 4.4, y + 4.6)], (16 + side * 4, round(y + 4))
    else:
        pts, hand = [(16.6, y), (16.4, y + 4.8), (11, y + 3)], (10, round(y + 3))
    p.put(sleeve_limb(p, pts, 4.0, 3.2, left), dy=p.bob, line=of_arm(p, "sleeve", "a", left))
    p.draw(["332", "221"], hand[0] - 1, hand[1] - 1, of_arm(p, "glove", "p", left), dy=p.bob)
    p.hands[left] = (hand[0], hand[1] + p.bob)


def arms_front(p):
    """Les deux bras de face ou de dos, à contretemps des jambes ; une cape les cache."""
    if p.look.get("cloak"):
        return
    for side in (-1, 1):
        left = (side > 0) != (p.view == BACK)
        if p.frame == GESTURE and left == waving_arm(p):
            continue
        if p.look.get("bent") and p.view == FRONT and left == (p.look["busy"] == "left"):
            bent_arm(p, left)
            continue
        swing = 0
        if p.beat in (0, 2):
            swing = 1 if (p.beat == 0) != (side < 0) else -1
        p.put(arm_front(p, side, -swing if p.view == BACK else swing), dy=p.bob, dim=0.25 if swing < 0 else 0.0)


def sleeve_limb(p, pts, w0, w1, left):
    """Membre habillé de la manche d'un bras (manche, bande lumineuse, avant-bras nu ou mécanique)."""
    cut = of_arm(p, "cut", 99, left) / 9
    return p.limb(pts, w0, w1, of_arm(p, "sleeve", "a", left), of_arm(p, "band", None, left), cut, of_arm(p, "bare", "p", left))


def arm_side(p, beat, x, dim=0.0):
    """Un bras de profil, à contretemps des jambes ; le plus proche de nous est le gauche dans la vue de gauche."""
    look = p.look
    left = (p.view == LEFT) == (dim == 0.0)
    if look.get("cloak"):
        return
    if look.get("bent") and left == (look["busy"] == "left"):
        bent_arm(p, left)
        return
    y = look["shoulder"] + 1.8
    reach = look.get("arm", 8) / 8
    elbow, wrist = [(dx * reach, dy * reach) for dx, dy in ARM_SWING[beat]]
    end = (x + wrist[0], y + wrist[1])
    out = sleeve_limb(p, [(x, y), (x + elbow[0], y + elbow[1]), end], 4.0, 3.4, left)
    hand = ("33.", "322") if beat == 2 else (".32", "321")
    out.alpha_composite(p.grid(hand, round(end[0]) - 2, round(end[1]), of_arm(p, "glove", "p", left)))
    p.put(out, dy=p.bob, dim=dim, line=None if dim else of_arm(p, "sleeve", "a", left))
    p.hands[left] = (round(end[0]) - 1, round(end[1]) + 1 + p.bob)


# ---------------------------------------------------------------- Têtes communes

def of_view(drawings, view):
    """Dessin d'une vue ; sans quatrième dessin, le profil droit reprend le gauche."""
    return drawings[min(view, len(drawings) - 1)]


FACE = grid_rows("""
ssssssssssss
ssssssssssss
sssssssssssr
sssssssssssr
rsssssssssrq
rsssssssssrq
rssssssssrrq
.rssssssrrq.
..qrrrrrqq..
""")
PROFILE = grid_rows("""
.sssssssss
.sssssssss
.sssssssss
.sssssssss
.sssssssss
ssssssssrr
.ssssssrrq
.ssssssrq.
..rrrrqq..
""")


def head(p):
    """Visage, regard, bouche puis cheveux (ou coiffe) du personnage."""
    look = p.look
    y = look["chin"] - 8
    out = p.blank()
    talks = p.frame == GESTURE
    eyes = look.get("lids", (["XX"], ["XX"])) if p.frame == BLINK else look["eyes"]
    if p.view == FRONT:
        out.alpha_composite(p.grid(FACE, 10, y))
        for lines, x in zip(eyes, look.get("eyes_x", (14 - len(eyes[0][0]), 18))):
            out.alpha_composite(p.grid(lines, x, y + 6 - len(lines)))
        out.alpha_composite(p.grid(["MM", "MM"], 15, y + 6) if talks else p.grid(look.get("mouth", ["qq"]), 15, y + 7))
    elif p.view != BACK:
        out.alpha_composite(p.grid(PROFILE, 8, y))
        out.alpha_composite(p.grid([r[-2:] for r in eyes[0]], 10, y + 6 - len(eyes[0])))
        out.alpha_composite(p.grid(["M", "M"], 9, y + 6) if talks else p.grid(["q"], 9, y + 7))
        out.alpha_composite(p.grid(["r", "s", "q"], 16, y + 3))
    lines, hx, hy = of_view(look["hair"], p.view)
    out.alpha_composite(p.grid(lines, hx, hy))
    p.put(out, dy=p.bob)


# ---------------------------------------------------------------- Assemblage

def wave_front(p):
    """Bras levé, paume ouverte, à côté du visage."""
    left = waving_arm(p)
    side = 1 if left != (p.view == BACK) else -1
    y = p.look["shoulder"] + 1.8
    x = 16 + side * (p.look.get("elbows", (9, 9))[0] - 1.5)
    pts = [(x, y), (x + side * 3, y + 0.4), (x + side * 3.2, y - 5)]
    p.put(sleeve_limb(p, pts, 3.6, 3.2, left), line=of_arm(p, "sleeve", "a", left))
    palm = ["3.2", "332", ".32"] if side < 0 else ["2.2", "221", "21."]
    p.draw(palm, round(x + side * 3.2) - 1, round(y - 8), of_arm(p, "glove", "p", left))


def wave_side(p, left):
    """Bras tendu vers l'interlocuteur, paume ouverte sous le regard."""
    y = p.look["shoulder"] + 2.0
    p.put(sleeve_limb(p, [(16, y), (12, y + 1.5), (7.5, y - 1.5)], 4.0, 3.2, left), line=of_arm(p, "sleeve", "a", left))
    p.draw(["3.3", "332", ".32"], 4, round(y - 5), of_arm(p, "glove", "p", left))


def body(p):
    """Buste ; l'ourlet d'un vêtement long balance avec le pas."""
    lines, x, y = of_view(p.look["body"], p.view)
    lean = {0: -1 if p.view in (FRONT, BACK) else 1, 2: 1}.get(p.beat, 0)
    hem = p.look.get("hem")
    p.put(p.grid(lines, x, y, lean=lean if hem else 0, start=hem or 0), dy=p.bob)


def neck(p):
    """Cou, du menton aux épaules."""
    look = p.look
    p.draw(["qqqq"] * (look["shoulder"] - look["chin"]), 14, look["chin"] + 1, dy=p.bob)


def neon_rim(img, color, k=0.65):
    """Reflet de néon sur l'arête droite de la silhouette, là où l'ombre se perdrait dans la nuit."""
    px = img.load()
    for y in range(img.height):
        xs = [x for x in range(img.width) if px[x, y][3] > 200]
        if len(xs) > 1 and xs[-1] - xs[-2] == 1:
            px[xs[-1], y] = lerp_color(px[xs[-1], y], color, k)


def inked(p) -> Image.Image:
    """Finition ordinaire : reflet de néon, contour encre, halos des objets lumineux."""
    neon_rim(p.img, p.look.get("rim", VIOLET[2]))
    out = add_outline(p.img, INK)
    for x, y, radius, color, alpha in p.glows:
        glow_on_empty(out, x, y, radius, radius, color, alpha)
    return out


def stand_flat(p):
    """Personnage de face ou de dos, du fond vers l'avant."""
    p.hook("behind")
    legs_front(p)
    neck(p)
    body(p)
    arms_front(p)
    p.hook("wear")
    head(p)
    if p.frame == GESTURE:
        wave_front(p)


def stand_side(p):
    """Personnage de profil ; une main qui porte un objet ne salue pas : le bras caché se lève à sa place."""
    busy = p.look.get("busy") == ("left" if p.view == LEFT else "right")
    waves = p.frame == GESTURE
    if waves and busy:
        wave_side(p, left=waving_arm(p))
    elif not waves or p.look.get("bent"):
        arm_side(p, OPPOSITE[p.beat], 15.0, dim=0.35)
    legs_side(p)
    p.hook("behind")
    neck(p)
    body(p)
    if busy or not waves:
        arm_side(p, p.beat, 16.6)
    p.hook("wear")
    head(p)
    if waves and not busy:
        wave_side(p, left=p.view == LEFT)


def render(look: dict, view: int, frame: int) -> Image.Image:
    """Une image de la feuille : la vue donne la rangée, `frame` la colonne."""
    p = Puppet(look, view, frame)
    look.get("draw", stand_flat if view in (FRONT, BACK) else stand_side)(p)
    p.hook("hold")
    out = look.get("finish", inked)(p)
    return out.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if view == RIGHT else out


def build_sheet(look: dict, out_path: str) -> None:
    """Assemble les 8 colonnes et 4 rangées d'un personnage."""
    sheet = Image.new("RGBA", (FW * 8, FH * 4), (0, 0, 0, 0))
    for view in range(4):
        for frame in range(8):
            sheet.alpha_composite(render(look, view, frame), (frame * FW, view * FH))
    sheet.save(out_path)


# ---------------------------------------------------------------- Kael

KAEL_BODY = grid_rows("""
.dddcccccbb.
dnedcccccbmb
endddcaccbmb
dndddcaccbmb
dndddcaccbmb
8n8887777m76
dndcccaccbmb
dndccbacbbmb
nddcbbabbbbm
ddbbbcacbbba
ddccccacccba
.abbbbabbba.
""")
KAEL_BODY_SIDE = grid_rows("""
..ddnccb..
.ddnccccb.
ddncccccbb
edncccccbb
edncccccbb
88n7777766
ddncccccba
dccmccccba
dccbmmmmba
dcbbccbbba
ddcccccbba
.bbbbbbba.
""")
KAEL_HAIR = grid_rows("""
......33.........
......343...33...
..33.3443..332...
..344434433332.2.
.3444344333332222
.344434433323322.
34443443333323221
34434333332322211
34333323323322211
.33.3223.22.22111
.32...32.....211.
.2....2......21..
.1............1..
..............0..
""")
KAEL_HAIR_BACK = grid_rows("""
.........33......
...33...343......
...343.3443..33..
..34443443333332.
.344434443333332.
.3444344333323322
34443444333323221
34434443333232221
34434333333232211
.3433332333222211
.3333323332222111
33233233222221111
.2212.3222.221.1.
..1...12....1....
""")
KAEL_HAIR_SIDE = grid_rows("""
.......33........
...3...343..33...
...34.3443.332...
..3444344333332..
.344434443333322.
.3443444333323222
34434443333323221
34434333333232211
.3433323332322211
.33.32.32.3222111
.2...2..2.322211.
........1.32211..
..........2211...
..........121....
""")
BAG_FRONT = grid_rows("""
.oooooooooooooooo.
onnnnnnnnnnnnnnnmm
onnnnnnnnnnnnnnnmm
nmmmmmmmmmmmmmmmml
nmmmmmmmmmmmmmmmml
nmmmmmmmmmmmmmmmml
nmmmmmmmmmmmmmmmml
""")
BAG_BACK = grid_rows("""
.....kkkkkk.....
.oooookkkkooooo.
ooooooooooooooom
oonnnnnnnnnnnnmm
onnnnnnnnnnnnnml
onnnnnnnnnnnnnml
onnnnnnnnnnnnnml
onnnnnnnnnnnnnml
onnnnnnnnnnnnnml
onnnnnnnnnnnnnml
onnnnnnnnnnnnnml
yxxxxxxwwwwwwwvu
nnnnnnnnnnnnnmml
mmmmmm7997mmmmll
.llllllllllllll.
""")
BAG_SIDE = grid_rows("""
..kkkkk...
.oooooooon
ooooooonnm
kkkkkkkkkk
onnnnnnnnm
onnnnnnnnm
onnnnnnnnm
onnnnnnnnm
onnnnnnnnm
onnnnnnnmm
yxxwwwwwvu
nnnnnnnnmm
.mmmmmmml.
""")
VITE_BIG = grid_rows("WW.....WW WWW...WW. .WW..WWW. .WWW.WW.. ..WWWWW.. ..WWWW... ...WW....")
VITE_SMALL = grid_rows("WW..WW .WW.W. .WWWW. ..WW..")
SCARF = grid_rows(".gh......hhg. ghihhhhhhhhgg hiiihhgghhhgf ghhhgghhhhggf .ffghhhhggff.")
SCARF_BACK = grid_rows(".ghhhhhhhhgg. hiihhhhhhhhgg ghhhgghhhhggf")
SCARF_SIDE = grid_rows("ghhhhhhhg. hiiihhhhgg .ghhhhhggf")
SCARF_TAIL = grid_rows("ihhg ihhg hhgg ihhg ihgg hhhg hghf g.g.")
# Pan d'écharpe : balancement de face, puis points de la traîne de profil et de dos, par colonne.
TAIL_SWAY = (0, 1, 0, -1, -1, 1, 1, 1)
TAIL_SIDE = {
    0: [(18, 17), (21.4, 16.2), (24.2, 16.8), (26.4, 18.4)],
    1: [(18, 17), (21.4, 16.4), (24.4, 17.2), (26.6, 19.2)],
    3: [(18, 17), (22, 15.2), (25.5, 16), (28.6, 14.4)],
    4: [(18, 17), (22, 15.8), (25.5, 14), (28.6, 14.8)],
    5: [(18, 17), (22, 16.2), (25.5, 14.6), (28.6, 13.2)],
    6: [(18, 17), (22, 15), (25.5, 15.4), (28.6, 13.6)],
}


def kael_behind(p):
    """Le sac-cube dépasse derrière lui, logo VITE sur le flanc."""
    if p.view == FRONT:
        p.draw(BAG_FRONT, 7, 13, dy=p.bob)
    elif p.view != BACK:
        p.draw(BAG_SIDE, 19, 16, dy=p.bob)
        # Le logo garde son sens de lecture dans la vue retournée.
        logo = VITE_SMALL if p.view == LEFT else [r[::-1] for r in VITE_SMALL]
        p.draw(logo, 21, 20, dy=p.bob, shadow=0.0)


def kael_wear(p):
    """L'écharpe ; de dos, le sac et son grand V passent devant le buste."""
    if p.view == FRONT:
        p.put(p.grid(SCARF_TAIL, 15, 20, lean=TAIL_SWAY[p.frame], start=3), dy=p.bob)
        p.draw(SCARF, 10, 16, dy=p.bob)
    elif p.view == BACK:
        p.draw(BAG_BACK, 8, 16, dy=p.bob)
        p.draw(VITE_BIG, 10, 19, dy=p.bob, shadow=0.0)
        sway = abs(TAIL_SWAY[p.frame]) * (1 + (p.beat or 0) % 2)
        p.put(p.limb([(19, 16), (22, 16.4), (24, 18.6), (24 + sway, 23)], 3.4, 3.0, "f"), dy=p.bob, line="f")
        p.draw(SCARF_BACK, 10, 14, dy=p.bob)
    else:
        p.put(p.limb(TAIL_SIDE.get(p.frame, TAIL_SIDE[0]), 3.4, 2.4, "f"), dy=p.bob, line="f")
        p.draw(SCARF_SIDE, 11, 15, dy=p.bob)


def kael_hold(p):
    """De profil gauche, on voit l'œil à l'iris fêlé d'or."""
    if p.view == LEFT and p.frame != BLINK:
        put_px(p.img, 11, 13 + p.bob, p.pal["Z"])


KAEL = {
    "ramps": {
        "0": ramp("#2e1b32 #542d35 #7a4338 #9f6041 #d09560"),
        "5": CYAN,
        "a": ramp("#1b1b3d #282a57 #3a3f78 #5661a6 #8a97dc"),
        "f": ramp("#5e1b33 #97303c #dd4a4c #ff8274 #ffb8a4"),
        "k": ramp("#4d1a1c #8a3218 #d9501f #ff8436 #ffc08a"),
        "p": skin(SKIN_LIGHT),
        "u": ramp("#39446a #6d7aa6 #aab6da #dfe7fb #ffffff"),
        "A": ramp("#1a1930 #2a2945 #403f60 #5e5d82 #8583ad"),
    },
    "inks": {"Y": rgba("#7a4a34"), "Z": rgba("#ffbf3f"), "S": rgba("#ff8436")},
    "rim": CYAN[2],
    "chin": 16, "shoulder": 18, "hip": 29,
    "eyes": (["XXX", ".WX", ".XY"], ["XXX", "WX.", "ZX."]),
    "hair": ((KAEL_HAIR, 8, 1), (KAEL_HAIR_BACK, 8, 1), (KAEL_HAIR_SIDE, 8, 1)),
    "body": ((KAEL_BODY, 10, 18), (KAEL_BODY, 10, 18), (KAEL_BODY_SIDE, 11, 18)),
    "elbows": (9, 10), "band": [4, "5"],
    "behind": kael_behind, "wear": kael_wear, "hold": kael_hold,
}


# ---------------------------------------------------------------- Orso

ORSO_HAIR = grid_rows("""
.....mmmmll.....
...lmnnnmmmll...
..lmnonnmmmmll..
.lmnonnnmmmmmll.
.lmnnnnmmmmmllk.
lnonnnnnmmmmmllk
mnmnmnmnmlmlmllk
lmlmlmlmlmlklklk
.3............1.
.3.443....443.1.
.3............1.
.32....NN....21.
.33N...NO...N21.
.244433332333211
.2433332..322211
.24332343322221.
.12433233232211.
.1243233223221..
..1332343222111.
..124323322211..
...1332323211...
....12322211....
.....112211.....
""")
ORSO_HAIR_BACK = grid_rows("""
.....mmmmll.....
...lmnnnmmmll...
..lmnonnmmmmll..
.lmnonnnmmmmmll.
.lmnnnnmmmmmllk.
lnonnnnnmmmmmllk
mnmnmnmnmlmlmllk
lmlmlmlmlmlklklk
.2433323332211..
.24333233232211.
.23432332322211.
.13323323232211.
.1232232222111..
..12.122.11.1...
.....rrrqq......
""")
ORSO_HAIR_SIDE = grid_rows("""
......mmmll......
....mnnnmmmll....
...mnonnmmmmll...
..mnonnnmmmmmll..
..mnnnnmmmmmmllk.
.nonnnnnmmmmmmllk
.nmnmnmnmlmlmllkk
.mlmlmlmlmlklklk.
..........332211.
..444.....3432211
..........r322211
..N.......s23221.
.NON.....2q2221..
..2444332322221..
.24433323322211..
.2433323332221...
.243323332221....
.124332332211....
..1332332211.....
..123323221......
...1232211.......
....11211........
""")
ORSO_BODY = grid_rows("""
..gghhhbbhhhgg..
gghihhhbbhhhhggf
ghihRhhbbhhRhggf
hihhRhhcbhhRhhgf
hihhRhhcbhhRhggf
hihhRhhcbhhRhggf
RRRRRRRcbRRRQQQQ
hhhhhhhcbhhhhggf
hhhhhhgcbhhhgggf
RRRRRRRcbRRRQQQQ
ghhhhggcbhhgggff
.ggggggbbggggff.
.cdcccccaccbbbb.
.bccccccaccbbba.
""")
ORSO_BODY_BACK = grid_rows("""
..gghhhhhhhhgg..
gghihhhhhhhhhggf
ghihRhhhhhhRhggf
hihhRhhhhhhRhhgf
hihhRhhhhhhRhggf
hihhRhhhhhhRhggf
RRRRRRRRRRRRQQQQ
hhhhhhhhhhhhhggf
hhhhhhhhhhhhgggf
RRRRRRRRRRRRQQQQ
ghhhhhhhhhhgggff
.gggggggggggfff.
.cdcccccaccbbbb.
.bccccccaccbbba.
""")
ORSO_BODY_SIDE = grid_rows("""
..ghhhhhgg..
.ghihhhhhggf
.hihhRhhhggf
hihhhRhhhggf
hihhhRhhhggf
hihhhRhhhggf
RRRRRRRRRQQQ
hhhhhhhhhggf
hhhhhhhhgggf
RRRRRRRRRQQQ
ghhhhhhgggff
.gggggggfff.
.cdccccbbbba
.bcccccbbba.
""")
LANTERN = grid_rows(".HIH. H...H GHIHG F898F F999F F898F GHIHG .FGF.")


def orso_lantern(p, x, y):
    """Lanterne LED, qui éclaire aussi le vêtement voisin."""
    p.draw(LANTERN, x - 2, y)
    tint_near(p.img, x + 0.5, y + 4.5, 7.0, CYAN[3], 0.45)
    p.glows.append((x + 0.5, y + 4.5, 7.0, CYAN[3], 120))


def orso_behind(p):
    """Tourné vers la droite, il porte la lanterne du côté caché."""
    if p.view == RIGHT:
        orso_lantern(p, 10, 26 + p.bob)


def orso_hold(p):
    """Lanterne au bout du bras gauche dans les autres vues."""
    if p.view != RIGHT:
        orso_lantern(p, *p.hands[True])


ORSO = {
    "ramps": {
        "0": ramp("#5c608a #8f97c0 #c3cbe4 #e8ecf8 #ffffff"),
        "5": CYAN,
        "a": ramp("#10142e #1a2146 #283463 #3d4e8a #6377b8"),
        "f": ramp("#6f2618 #c2451c #ff7a2a #ffa650 #ffd9a0"),
        "k": ramp("#17172c #282a45 #41446a #646993 #959bc4"),
        "p": skin(ramp("#a8604a #d9906c #f0bd96")),
        "u": ramp("#1c1524 #35272f #594340 #846754 #b0917a"),
        "A": ramp("#12162a #1e2540 #303a5c #4a5680 #6d7aa6"),
        "F": STEEL[1:],
    },
    "inks": {"Y": rgba("#4a6a9a"), "N": rgba("#e2866c"), "O": rgba("#c9675a"), "R": rgba("#e6eeff"), "Q": rgba("#a3b0d6")},
    "rim": CYAN[2],
    "chin": 16, "shoulder": 18, "hip": 30, "boot": 3, "elbows": (11, 11), "busy": "left",
    "eyes": (["WX", "XY"], ["WX", "XY"]),
    "hair": ((ORSO_HAIR, 8, 1), (ORSO_HAIR_BACK, 8, 1), (ORSO_HAIR_SIDE, 7, 1)),
    "body": ((ORSO_BODY, 8, 18), (ORSO_BODY_BACK, 8, 18), (ORSO_BODY_SIDE, 10, 18)),
    "behind": orso_behind, "hold": orso_hold,
}

# ---------------------------------------------------------------- Mira

MIRA_HAIR = grid_rows("""
.......23322......
.....2334443322...
....23444433322...
...2344443333222..
..013444333333222.
..01HIIGGFHIIG332.
..01H98GFFH98G3321
..01H87G..H87G4321
..01.GF....GF43321
..01.........43321
..0...........3321
..r...........3321
..q...........3221
..............3321
..............3321
.............33321
.............3321.
.............321..
..............21..
""")
MIRA_HAIR_BACK = grid_rows("""
......23322.......
....23444332......
...2344433322.....
.234444333322110..
.234443333322110..
.GHHGGGGGGGFFF0FF.
.FGGFFFFFFFFFF0FF.
2344433332322110..
2344433323322110..
2344333332221100..
2343333323221100..
234333332322210r..
.2333332222210.q..
.233333222210.....
..23333222210.....
...2333222110.....
...233322211......
....2332221.......
......221.........
""")
MIRA_HAIR_NEAR_SHAVED = grid_rows("""
.....23322.......
...2344333322....
..234433332222...
.234433332222211.
.344333322222221.
HIIGGGGGGFFFFF11.
98GHFFFFFFFFFF111
87G2221000011221.
GG..1101001012211
.....010010012211
.....0r9010001221
.......s000001221
.......q0..001211
.............1221
..............121
..............11.
""")
MIRA_HAIR_NEAR_LONG = grid_rows("""
.....23322.......
...234433322.....
..23443333222....
.2344333322221...
.34433332322221..
HIIGGGGGGFFFFF1..
98GHFFFFFFFFFF1..
87G344333222221..
GG.2344332322221.
....344332322211.
....244332322211.
....234332322211.
.....34433232211.
.....2343322211..
......344322211..
......2433221....
.......33221.....
.......2321......
........21.......
""")
MIRA_BODY = grid_rows("""
..debffbdc..
cdeebffbdccb
deddcgfbccbb
dedccgfbccba
deccbgfbccba
ddcccgfbcbba
ddcccgfbcbba
dcccbgfabbba
cbcbcfababaa
bababababaaa
klmmonmmlllk
""")
MIRA_BODY_BACK = grid_rows("""
..debbbbbd..
cdeeccccdccb
dedccccccbbb
dedcccccccba
dedcc55ccbba
ddcc5885cbba
ddccc55ccbba
dcccccccbbba
cbcbcbababaa
bababababaaa
klmmmmmmlllk
""")
MIRA_BODY_SIDE = grid_rows("""
..ddcccbb.
.dedccccbb
dedcccccbb
dedcccccba
ddccccccba
ddcccccbba
dcccccbbba
dccccbbbaa
.cbcbababa
.babababaa
.mnommllk.
""")

MIRA = {
    "ramps": {
        "0": ramp("#3f1626 #7a2b2a #b94a2c #e87a3c #ffb26b"),
        "5": CYAN,
        "a": ramp("#0b2a3f #10495a #1a7a80 #2fb0a6 #7fe6d0"),
        "f": ramp("#14132a #24233f #3a3a5c #5a5c84 #8b8fb8"),
        "k": ramp("#2a1a2a #4d2f33 #7c4c3c #b07850 #e6b07a"),
        "p": skin(SKIN_LIGHT),
        "u": ramp("#1c1524 #35272f #594340 #846754 #b0917a"),
        "A": ramp("#1a1730 #2b2745 #423c60 #615a84 #8a83ab"),
        "F": STEEL[1:],
    },
    "inks": {"Y": rgba("#2f9c8c"), "R": rgba("#c9534f")},
    "chin": 16, "shoulder": 18, "hip": 29, "boot": 3, "slim": True, "rim": MAGENTA[2],
    "eyes": (["XXX", ".WX", ".XY"], ["XXX", "WX.", "YX."]),
    "mouth": ["RR"],
    "sleeve": "a", "cut": (99, 2), "bare": ("p", "F"), "glove": ("p", "F"), "band": (None, [5, "5"]),
    "hair": ((MIRA_HAIR, 7, 1), (MIRA_HAIR_BACK, 7, 1), (MIRA_HAIR_NEAR_LONG, 8, 1), (MIRA_HAIR_NEAR_SHAVED, 8, 1)),
    "body": ((MIRA_BODY, 10, 18), (MIRA_BODY_BACK, 10, 18), (MIRA_BODY_SIDE, 11, 18)),
}

# ---------------------------------------------------------------- Sahar

SAHAR_HAIR = grid_rows("""
......1221......
.....123321.....
.....122221.....
....1211111.....
...123dW3221....
..1234WW32221...
.1234WWW222221..
.123WWe23222221.
.12WWe1.2322221.
.1deW1...122221.
.1cd.......1221.
.12.........121.
.12..........11.
.11...........1.
.1............1.
""")
SAHAR_HAIR_BACK = grid_rows("""
......1221......
.....123321.....
....12332221....
....12222211....
...1111111111...
..123332222211..
.12333322222211.
.12333222222211.
.12322222222211.
.11222222222111.
.11122222221111.
..111222221111..
..011122211110..
...0111111100...
.....rrrqq......
""")
SAHAR_HAIR_SIDE = grid_rows("""
............122..
...........12332.
......112dc232221
....12dWWd22.1221
...1WWWd3322.111.
..WWWd33322211...
.WWWd333222221...
.WWd33332222211..
.dd2322222222211.
.c2...122222211..
......r12222111..
......s.121111...
......q..111.....
""")
SAHAR_BODY = grid_rows("""
...eehhgfd....
cdeeehhgfdddcb
deeedThThcddcb
deedcThhTccdcb
deedchTTgcddcb
deedchihgc7dcb
deedchihg777cb
deedchhhgc7ccb
ddedchhhgccccb
ddedchhggfccbb
ddedchhggfccbb
dddddgghgfccba
cdddcghggfccba
cdddc.ff..ccba
cdddc.....ccba
cddcc.....bcba
cddcc.....bcba
.bccb.....bba.
""")
SAHAR_BODY_BACK = grid_rows("""
...eeeeedd....
cdeeeeeeedddcb
deeedd77dddccb
deeddd77dddccb
deed777777dccb
deed777777dccb
deeddd77dddccb
deeddd77dddccb
dedddddddddccb
dedcccccccdccb
ddedddcddddcbb
ddeddddcdddcba
ddeddddcddccba
cdeddddcddccba
cdeddddcddcbba
cdddddcbddcbba
cdddddcbdccbba
.bccccbbccbba.
""")
SAHAR_BODY_SIDE = grid_rows("""
...hdeedd..
.hhdeeeedc.
.hhdeeeddcb
.hhdeeddccb
hhdeeedddcb
hhdeedddccb
hhdeedddccb
hhdeedddccb
.hdeedddccb
.hdeedddccb
.gdeedddccb
.gdedddcccb
.gdedddcccb
..dedddcccb
..deddcccba
..ddddcccba
..dddcccbba
...bbbbbba.
""")

SAHAR = {
    "ramps": {
        "0": ramp("#0c0b1e #1b1a35 #2e2c52 #48457a #716db0"),
        "5": [GREEN[0], GREEN[1], GREEN[2], GREEN[3], WHITE],
        "a": ramp("#57608a #8e98bd #c3cbe2 #e9eefb #ffffff"),
        "f": ramp("#0c2b2e #134640 #1f6a55 #34936c #6cc697"),
        "p": skin(ramp("#6b3c2c #9a5f42 #c08558")),
        "u": ramp("#1c1524 #35272f #594340 #846754 #b0917a"),
        "A": ramp("#15172c #21253f #333a5a #4d5680 #7180aa"),
    },
    "inks": {"Y": rgba("#5a3324"), "T": rgba("#5fd8ec"), "R": rgba("#8e3b38")},
    "rim": CYAN[2],
    "chin": 16, "shoulder": 18, "hip": 30, "slim": True, "elbows": (10, 10), "hem": 9,
    "eyes": (["XXX", ".WX", ".XY"], ["XXX", "WX.", "YX."]),
    "mouth": ["RR"],
    "hair": ((SAHAR_HAIR, 8, 1), (SAHAR_HAIR_BACK, 8, 1), (SAHAR_HAIR_SIDE, 8, 1)),
    "body": ((SAHAR_BODY, 9, 18), (SAHAR_BODY_BACK, 9, 18), (SAHAR_BODY_SIDE, 11, 18)),
}

# ---------------------------------------------------------------- Lou

LOU_HAIR = grid_rows("""
...G..........G...
..GIG........GIG..
..GJG..llll..GJG..
.GIJIGlm33mlGIJIG.
.GJJJl343333lJJJG.
..mll3444333322l..
..23444333332221..
..34433332332222..
.2433323332322221.
.G23323223232221G.
GI2323.23.32.221FF
GJ22.2..2..2..21JF
GI22..........21IF
GI2...........1.IF
.G............1G..
""")
LOU_HAIR_BACK = grid_rows("""
...G..........G...
..GIG........GIG..
..GJG..llll..GJG..
.GIJIGlm33mlGIJIG.
.GJJJl343333lJJJG.
..mll3444333322l..
..23444333332221..
..34433333322221..
.2433333233222221.
.G24333323322221G.
GI23433323322221FF
GJ23332332232221JF
GI22323323222211IF
GI22323222322211IF
.G1222122122211G..
...1211221211.1...
.....1..1..1......
""")
LOU_HAIR_SIDE = grid_rows("""
.........G.......
........GIG......
........GJG......
.......GIJIG.....
....33.GJJJGl....
..344433mmm322...
.3444333m3m2221..
.4443333m3m22221.
34433333m3m22222.
2433233GHHG222221
.3323.GIJJIG22221
.2.1..GJWWJG22221
.1....GIJJIG2221.
.......GHHG12211.
........12212.21.
.........1.1..1..
""")
LOU_BODY = grid_rows("""
...ddbbbbdd...
cddedbbbbdddcb
deeedWccWdcccb
deddcWccWcccba
deddcccccccbba
dedXcccccccbba
dedcXccccccbba
dedXccXXXccbba
dddcccccccbbba
ddcbbbbbbbcbba
dcbcccccccabba
dcbccccccccaba
ccccccccccbbba
bcbcbcbcbababa
.babababababa.
""")
LOU_BODY_BACK = grid_rows("""
...cdddddcc...
cddecdddccdccb
deeedccccdcccb
deddcbbbbccbba
dedddcccccbbba
dedckcccckcbba
dedckkkkkkcbba
dedckhkkhkcbba
dddckkkkkkcbba
ddccckhhkccbba
dccccccccccbba
dccccccccccbba
cccccccccbbbba
bcbcbcbcbababa
.babababababa.
""")
LOU_BODY_SIDE = grid_rows("""
...cddccc..
.ddedbbccb.
deedcccbbbb
deddcccccba
dedccccccba
dedccccccba
dedccccccba
dddccccccba
ddccccccbba
dccccccccba
dcccccccbba
dccccccbbba
cccccccbbba
bcbcbcbabaa
.babababaa.
""")

LOU = {
    "ramps": {
        "0": ramp("#82566e #c4957d #efd391 #fff1c0 #ffffff"),
        "5": CYAN,
        "a": ramp("#6e3f1f #b8791f #f2b91d #ffdf3e #fff6a8"),
        "f": MAGENTA,
        "k": ramp("#141228 #26244a #403d70 #625f9c #8e8bc8"),
        "p": skin(SKIN_LIGHT),
        "u": ramp("#4a0f47 #98206e #f0358f #ff8cc0 #ffe0ef"),
        "A": ramp("#141228 #211f3e #343158 #4e4a7c #726ea4"),
        "F": ramp("#26244a #3a3f78 #127aa8 #25c9f0 #e4fdff"),
    },
    "inks": {"Y": rgba("#6a4fd0"), "S": WHITE, "R": rgba("#c9534f")},
    "rim": MAGENTA[2],
    "chin": 19, "shoulder": 21, "hip": 32, "slim": True, "elbows": (10, 10), "arm": 9,
    "eyes": (["WX", "XX", "XY"], ["WX", "XX", "XY"]),
    "mouth": ["RR"],
    "hair": ((LOU_HAIR, 7, 2), (LOU_HAIR_BACK, 7, 2), (LOU_HAIR_SIDE, 8, 2)),
    "body": ((LOU_BODY, 9, 20), (LOU_BODY_BACK, 9, 20), (LOU_BODY_SIDE, 11, 20)),
}

# ---------------------------------------------------------------- Ève Hélias

EVE_HAIR = grid_rows("""
.....233322.....
...2344433322...
..234443333222..
.23444333332221.
.23443333322221.
2344433333222211
2344333332222211
23443332..222211
2343.......22211
2343........2211
2343........2211
2343........2211
1343........2211
.233........221.
..21........21..
""")
EVE_HAIR_BACK = grid_rows("""
.....233322.....
...2344433322...
..234443333222..
.23444333332221.
.23443333322221.
2344433333222211
2344333333222211
2343333333222211
2343333323222211
2343323323222211
2343323323222111
2333323323222111
1333223322222111
.23322332222211.
..122112211111..
""")
EVE_HAIR_SIDE = grid_rows("""
.....233322.....
...2344333222...
..234443332222..
.23444333322221.
.24443333322221.
2344333333222211
2343333333222211
.343233333222211
..32.33333222211
.....34333222211
.....23433222211
.....23433222211
.....23433222211
......234322221.
.......1222111..
""")
EVE_BODY = grid_rows("""
....gggg....
.cdehhhhdcc.
cdeeeedhdccb
deeeedhgcccb
deeedhgccccb
deeedhgcccbb
deedhgccccbb
deedhgcccccb
dedhgccccccb
ggghhhhhhggg
deeeddccccbb
deeedddccccb
deeedddcccgg
deeeddccgg..
deeddccg....
deeddcg.....
deddcg......
dddgg.......
.gg.........
""")
EVE_BODY_BACK = grid_rows("""
....gggg....
.cdehhhhdcc.
cdeeeedddccb
deeeedcddccb
deeeddcdcccb
deeeddcdccbb
deeeddcdccbb
deeeddcdcccb
deeeddcdcccb
ggghhhhhhggg
deeedddcccbb
deeedddccccb
ggeedddccccb
..ggeddccccb
....gddcccba
.....gdcccba
......gdccba
.......ggdbb
.........gg.
""")
EVE_BODY_SIDE = grid_rows("""
...gggg....
..dhhhhdc..
.deeeeddcb.
.deeeeddccb
deeeedddccb
deeeedddccb
.deeedddccb
.deeeddccbb
.deeeddccbb
.gghhhhhggg
.deeedddccb
.deeeddddcb
.ggeeddddcb
...geeddccb
....gdddccb
.....gddccb
......gdccb
.......gdcb
........gg.
""")
SUN_EARRING = grid_rows(".g. hih iWh ghg")


def eve_hold(p):
    """Boucle d'oreille soleil, seule tache d'or vif sur le blanc."""
    if p.view == LEFT:
        return
    x = {FRONT: 7, BACK: 22, RIGHT: 15}[p.view]
    p.draw(SUN_EARRING, x, 12 + p.bob)
    p.glows.append((x + 1.5, 14.5 + p.bob, 5.0, GOLD[2], 110))


EVE = {
    "ramps": {
        "0": ramp("#4a4c78 #858bb6 #bcc2e0 #e8ebf8 #ffffff"),
        "a": ramp("#6a6690 #a9a5c6 #dad7e6 #f7f3f2 #ffffff"),
        "f": GOLD,
        "p": skin(ramp("#a86f62 #dca690 #f9dcc6")),
        "u": GOLD,
        "A": ramp("#43426a #74729c #a9a7c6 #d2d0e2 #f2f0f6"),
    },
    "inks": {"Y": rgba("#a8652a"), "R": rgba("#b3203f")},
    "rim": GOLD[3],
    "chin": 15, "shoulder": 17, "hip": 28, "slim": True, "band": [7, "f"],
    "eyes": (["XXX", ".WX", ".YX"], ["XXX", "WX.", "YX."]),
    "mouth": ["RR"],
    "hair": ((EVE_HAIR, 8, 1), (EVE_HAIR_BACK, 8, 1), (EVE_HAIR_SIDE, 8, 1)),
    "body": ((EVE_BODY, 10, 16), (EVE_BODY_BACK, 10, 16), (EVE_BODY_SIDE, 11, 16)),
    "hold": eve_hold,
}

# ---------------------------------------------------------------- Inès, et AUBE qui lui a pris sa silhouette

INES_HAIR = grid_rows("""
.....233322.....
...2344333222...
..234443233222..
.23444332333221.
.23443323333221.
2344433223332211
2344332123332211
23443321.2332211
23432.1..1.22211
2342.......22211
2332........2211
2332........2211
2332........2211
.332........221.
.21.........231.
""")
INES_HAIR_BACK = grid_rows("""
.....233322.....
...2344333222...
..234443333222..
.23444333332221.
.23443333332221.
2344433333322211
2344333333322211
2343333323222211
2343323323222211
2333323322222111
1233323322222111
1233232322221111
.12323222222111.
..122223332211..
....12233221....
""")
INES_HAIR_SIDE = grid_rows("""
.....233322......
...2344333222....
..234443333222...
.23444333332221..
.24443333332221..
2344333333222211.
2343323333222211.
.332.23333222211.
.32...2333322211.
.2.....233322221.
.......1s33222211
.......qs13322211
.........12333221
..........1233221
...........122211
""")
BRAID = grid_rows("""
.2332.
234321
.23321
..2343
.12332
.23211
234321
.23321
..2343
.12332
.23211
.13321
..UVU.
..232.
...21.
""")
INES_BODY = grid_rows("""
....dssssc....
.hijddssddihg.
.iiidddddciihg
.iihddddccihhg
.iihdddcccihgg
.iihdddcccihgg
.iihdddcccihgg
.ihhddcccbhhgg
.hhgddcccbhgg.
..gbbbbbbbbg..
..dddddcccccb.
.ddedddcccbcb.
.ddedcddccbcbb
dddedcddccbccb
ddeddcddcccbcb
ddeddcddcccbcb
eeeddddddccccb
.bbbbbbbbbbbb.
""")
INES_BODY_BACK = grid_rows("""
....hiihhg....
.hiiiihhhhhhg.
.iiiihhhhhhhgg
.iiihhhhhhhhgg
.iiihhhhhhhhgg
.iiihhhhhhhggg
.iiihhhhhhhggg
.iihhhhhhhhggg
.hhhhhhhhhggg.
..gbbbbbbbbg..
..dddddcccccb.
.ddedddcccbcb.
.ddedcddccbcbb
dddedcddccbccb
ddeddcddcccbcb
ddeddcddcccbcb
eeeddddddccccb
.bbbbbbbbbbbb.
""")
INES_BODY_SIDE = grid_rows("""
...dshhhg...
..ddiihhhg..
.dddiihhhgg.
.ddiiihhhgg.
.ddiiihhhgg.
.ddiihhhhgg.
.ddiihhhggg.
.ddihhhhgg..
.dcihhhhgg..
..bbbbbbbb..
..dddddccccb
.ddeddccccbb
.ddedddccbcb
dddeddcccbcb
ddedddcccbcb
ddeddddccbcb
eeedddddcccb
.bbbbbbbbbb.
""")


def ines_wear(p):
    """La longue tresse : ramenée sur l'épaule de face, dans le dos sinon."""
    lean = {0: -1, 1: 0, 2: 1, 3: 0}.get(p.beat, 0)
    x, y = {FRONT: (7, 16), BACK: (13, 16)}.get(p.view, (20, 15))
    if p.view in (LEFT, RIGHT):
        lean = 0 if p.beat is None else 1 + p.beat % 2
    p.put(p.grid(BRAID, x, y, lean=lean, start=4), dy=p.bob)


INES = {
    "ramps": {
        "0": ramp("#2e1b32 #542d35 #7a4338 #9f6041 #d09560"),
        "a": ramp("#1b2f78 #2a55ae #3f86dc #79b9f4 #c6e6ff"),
        "f": ramp("#7a5a4c #c49b62 #efd58c #fff0b8 #fffbe4"),
        "p": skin(SKIN_LIGHT),
        "u": ramp("#4a2a35 #7c4c3c #b07850 #e6b07a #ffe0b4"),
        "A": skin(SKIN_LIGHT),
    },
    "inks": {"Y": rgba("#7a4a34"), "R": rgba("#d8605a"), "U": CORAL[0], "V": CORAL[2]},
    "rim": MAGENTA[2],
    "chin": 17, "shoulder": 19, "hip": 33, "slim": True, "hem": 10, "tread": 1, "sleeve": "f", "cut": 4,
    "eyes": (["XX", "WX", "XY"], ["XX", "WX", "XY"]),
    "mouth": ["RR"],
    "hair": ((INES_HAIR, 8, 2), (INES_HAIR_BACK, 8, 2), (INES_HAIR_SIDE, 8, 2)),
    "body": ((INES_BODY, 9, 19), (INES_BODY_BACK, 9, 19), (INES_BODY_SIDE, 10, 19)),
    "wear": ines_wear,
}


def hologram(p) -> Image.Image:
    """Finition d'AUBE : balayage une ligne sur deux, tranche décalée qui descend, pieds qui se défont en lumière."""
    lined = add_outline(p.img, p.ink)
    out = p.blank()
    src, px = lined.load(), out.load()
    slip = 8 + p.frame * 11 % 27
    for y in range(FH):
        dx = 1 if slip <= y < slip + 2 else 0
        alpha = (240 if y % 2 else 196) * (1.0 if y < 35 else 1.0 - (y - 34) * 0.09)
        for x in range(FW - dx):
            if src[x, y][3]:
                px[x + dx, y] = (*src[x, y][:3], int(alpha))
    glow_on_empty(out, 16, 39.5, 11, 2.6, CYAN[3], 210)
    glow_on_empty(out, 16, 22, 15, 21, CYAN[2], 70)
    return out


AUBE = {
    **INES,
    "ramps": {
        "0": ramp("#0c3f78 #1575b4 #27b2e6 #7de6ff #e6fdff"),
        "a": ramp("#0e4a86 #1b84c6 #41c6f4 #9df0ff #f4feff"),
        "f": ramp("#8a5a2a #cf8f3a #ffc55c #ffe8a4 #fffbe6"),
        "p": ramp("#1a86b8 #4fc4e6 #9ce8f8 #dcfbff #ffffff"),
        "u": ramp("#8a5a2a #cf8f3a #ffc55c #ffe8a4 #fffbe6"),
        "A": ramp("#1a86b8 #4fc4e6 #9ce8f8 #dcfbff #ffffff"),
    },
    "inks": {"X": rgba("#0a2c5c"), "M": rgba("#1575b4"), "Y": rgba("#ffc55c"), "R": rgba("#2f9fd4"), "U": GOLD[1], "V": GOLD[3]},
    "ink": rgba("#0a2c5c"), "finish": hologram,
}

# ---------------------------------------------------------------- Mme Achour

ACHOUR_HAIR = grid_rows("""
......1221......
.....233321.....
.....234321.....
....1222221.....
...1233333211...
..123443332221..
.12344333322221.
.13433233232221.
.132........221.
.12kkk....kkk21.
.1k...k..k...k1.
..k...kkkk...k..
..k...k..k...k..
...kkk....kkk...
................
""")
ACHOUR_HAIR_BACK = grid_rows("""
......1221......
.....233321.....
.....234321.....
....1222221.....
...1233333211...
..123443332221..
.12344333322221.
.12343333322221.
.12333323322221.
.12332333232211.
.11232323222211.
..122232222211..
..112222222111..
...1122122111...
.....rrrqq......
""")
ACHOUR_HAIR_SIDE = grid_rows("""
...........122..
..........23332.
..........23432.
....1222211221..
...123333322221.
..1234433322221.
.12344333332221.
.13432333332221.
..2...233333221.
.kkk...23332221.
kL..kkkk332211..
kL..k..s23221...
kL..k..r1221....
.kkk....121.....
................
""")
ACHOUR_BODY = grid_rows("""
...hhiihhg....
cdehiiiihgdccb
deedhiihgddccb
dedchiihgcdcba
dedcchhgccdcba
dedccXhgbcdcba
dddccchgbccbba
dddccXhgbccbba
ddccccgfbccbba
cddccXgfbcbbaa
.bccccgfbbbaa.
.BCDCBCDCBBBA.
.BCDCBCDCBBBA.
.CCDCBCCCBCBA.
.CDCCBCDCBCBA.
.BBBBABBBABAA.
""")
ACHOUR_BODY_BACK = grid_rows("""
...cddddcc....
cdeedddddddccb
deeeddddddcccb
deedddddddccba
deddddddddccba
deddddddddccba
ddddddddddccba
ddddddddddcbba
dddddddddccbba
cddddddddcbbaa
.bcccccccbbaa.
.BCDCBCDCBBBA.
.BCDCBCDCBBBA.
.CCDCBCCCBCBA.
.CDCCBCDCBCBA.
.BBBBABBBABAA.
""")
ACHOUR_BODY_SIDE = grid_rows("""
...hhddcc..
..hieeddccb
.hideeddccb
.hdeeeddccb
.hdeeddcccb
.hdeeddccba
.gdeeddccba
.gddeddccba
.gddddccbba
..cdddccbba
..bccccbba.
.BCDCCBBBA.
.CDCCBCBBA.
.CDCCBCBBA.
.CDCBCCBBA.
.BBBABBAA..
""")
TOTE = grid_rows("""
.6...5..
..676...
.k.65.k.
k.....k.
FGFGFGF.
GHGHGHF.
FGFGFGF.
GHGHGHF.
FGFGFGF.
GFGFGF..
""")


def achour_behind(p):
    """Tournée vers la droite, elle porte le cabas du côté caché."""
    if p.view == RIGHT:
        p.draw(TOTE, 6, 29 + p.bob)


def achour_hold(p):
    """Cabas à carreaux au bout du bras gauche dans les autres vues."""
    if p.view != RIGHT:
        x, y = p.hands[True]
        p.draw(TOTE, x - 3, y - 3)


ACHOUR = {
    "ramps": {
        "0": ramp("#6b6890 #a4a3c6 #d6d6e8 #f4f3fa #ffffff"),
        "5": GREEN,
        "a": ramp("#3a0f2a #641a38 #96284a #c44a62 #ea8a92"),
        "f": ramp("#7d6a80 #b7a5ae #ead9d0 #fff3e4 #ffffff"),
        "k": ramp("#8e2742 #4d2f33 #7c4c3c #b07850 #e6b07a"),
        "p": skin(ramp("#94604a #c78e6c #e6b793")),
        "u": ramp("#2a1f38 #47385a #6d5a80 #9a87a8 #c8b8d0"),
        "A": ramp("#1f1a36 #332c50 #4c4470 #6d6493 #958cb8"),
        "F": ramp("#b9476c #f08aa4 #fff0f0"),
    },
    "inks": {"R": rgba("#a8524e"), "L": rgba("#f6e6da")},
    "rim": CYAN[2],
    "chin": 21, "shoulder": 23, "hip": 37, "slim": True, "hem": 11, "tread": 1, "arm": 7, "busy": "left", "elbows": (10, 10),
    "eyes": (["WLL", "LXX", "LXX"], ["WLL", "XXL", "XXL"]), "eyes_x": (11, 18),
    "lids": (["LLL", "LLL", "LXX"], ["LLL", "LLL", "XXL"]),
    "mouth": ["RR"],
    "hair": ((ACHOUR_HAIR, 8, 6), (ACHOUR_HAIR_BACK, 8, 6), (ACHOUR_HAIR_SIDE, 8, 6)),
    "body": ((ACHOUR_BODY, 9, 23), (ACHOUR_BODY_BACK, 9, 23), (ACHOUR_BODY_SIDE, 11, 23)),
    "behind": achour_behind, "hold": achour_hold,
}

# ---------------------------------------------------------------- Tomas

TOMAS_HAIR = grid_rows("""
......nnnn......
....oonnnnmm....
...ooWnnnWnmmm..
..oonWWnWWnmmmm.
..oonnWWWnnmmml.
.oonnnnWnnnmmmll
.DDCCCCBBBBBBAA.
.CBBBBBBBBBAAAAA
..11.1.11.1.111.
..1..........11.
..X..........1X.
..X...........X.
..XT.........TX.
...XT.......TX..
...TXT.qq.TTXT..
....TXTTTTTX....
......XXXX......
""")
TOMAS_HAIR_BACK = grid_rows("""
......nnnn......
....oonnnnmm....
...ooknnknnkmm..
..oooknnknnkmmm.
..oonknnknnkmml.
.oonnknnknnkmmll
.nnnnnnnnnnmmmll
.lllllll77lllkkk
..2221221221111.
..1221211221211.
..1122111221111.
..0121211211210.
...01121121110..
....0110110.....
.....qrrqq......
""")
TOMAS_HAIR_SIDE = grid_rows("""
.....nnnnn......
...oonnnnnmm....
..oonnnnnnnmmm..
.oonnkkkkkkkmmm.
.onnnnnnnnnnmmml
oonnkkkkkkkkmmll
DDCCCCnnnnmmmmll
CBBBBBBBllllllkk
..1.1.112221111.
.......12211211.
.......X1r12111.
.......X.s1211..
.......XTq110...
..T...XTTT0.....
.TTTTXTTT.......
..TXXTTT........
""")
PONCHO = grid_rows("""
.......dddccc.......
......cdeddcbb......
....ddeccccccbbb....
...deeddccccccbbb...
...deeddcccccccbbb..
..deedddcccccccbbb..
..deeddccccccccbbba.
..xxxxxxxxwwwwwwvvv.
.deedddccccccccbbbba
.deeddcdccccccccbbba
.deeddccccccccbcbbba
.deedddcccccccbcbbba
deeedddccccccccbbbaa
deeddcdcccccccbcbbaa
deeddddcccccccbcbbaa
cdddcccccccccbbbbbaa
.bccbbbcccbbbbabbaa.
""")
PONCHO_SIDE = grid_rows("""
....dddccb....
...deedccbb...
..deedccccbb..
..deeddcccbb..
.deeddcccccbb.
.deeddcccccbb.
.deedddccccbba
.xxxxxwwwwwvvv
deeddddccccbba
deeddcdccccbba
deeddccccccbba
deedddcccccbba
deedddccccbbba
deeddcdcccbbaa
deedddccccbbaa
cdddcccccbbbaa
.bccbbccbbbaa.
""")


def tomas_wear(p):
    """Le V de la plateforme, dans le dos et sur la poitrine : il travaille aussi pour VITE."""
    if p.view in (FRONT, BACK):
        p.draw(["m..mm", "mm.m.", ".mmm.", "..m.."], 14, 20, dy=p.bob, shadow=0.0)


TOMAS = {
    "ramps": {
        "0": ramp("#17122a #2c2038 #45304a #67495e #8f6f7e"),
        "5": RED + [WHITE],
        "a": ramp("#4c6b1f #86b51f #c6ee2c #e6ff62 #fbffc8"),
        "k": ramp("#4d1a1c #8a3218 #e05a1f #ff8a3c #ffc08a"),
        "p": skin(ramp("#9a5f4a #cf9472 #ecc19c")),
        "u": ramp("#1f2036 #3c4060 #6d7aa6 #dfe7fb #ffffff"),
        "A": ramp("#14152a #22253f #353a5a #505779 #747ba0"),
    },
    "inks": {"Y": rgba("#5a4632"), "T": rgba("#b98a72"), "v": rgba("#8391bb"), "w": rgba("#c3cbe4"), "x": WHITE},
    "rim": MAGENTA[2],
    "chin": 16, "shoulder": 17, "hip": 30, "cloak": True, "hem": 8, "sleeve": "A",
    "eyes": (["XXX", ".XY", ".qq"], ["XXX", "YX.", "qq."]),
    "hair": ((TOMAS_HAIR, 8, 1), (TOMAS_HAIR_BACK, 8, 1), (TOMAS_HAIR_SIDE, 8, 1)),
    "body": ((PONCHO, 6, 17), (PONCHO, 6, 17), (PONCHO_SIDE, 9, 17)),
    "wear": tomas_wear,
}

# ---------------------------------------------------------------- Docker

DOCKER_HAIR = grid_rows("""
......mnnnmm......
....mnoonnnmmm....
...mnoonnnnnmmm...
..mnooonnnnnnmml..
..mnoonvxxvnnmml..
..mnonnv99vnnmmll.
.onnnnnnnnnnnnmml.
onnnmmmmmmmmmmlllk
..kk1111111111kk..
..1............1..
..1............1..
..1............0..
..................
.....01111110.....
.....10....00.....
""")
DOCKER_HAIR_BACK = grid_rows("""
......mnnnmm......
....mnoonnnmmm....
...mnoonnnnnmmm...
..mnooonnnnnnmml..
..mnoonnnnnnnmml..
..mnonnnnnnnnmmll.
.onnnnnnnnnnnnmml.
onnnmmmmmmmmmmlllk
..kk1111111111kk..
..11222111211110..
..11221111111110..
..01211111111110..
...011111111110...
....0111111110....
......qrrrqq......
""")
DOCKER_HAIR_SIDE = grid_rows("""
.....mnnnmm......
...mnoonnnmmm....
..mnooonnnnmmm...
.mnooonnnnnnmml..
xvnoonnnnnnnmml..
99nonnnnnnnnmmll.
xvnnnnnnnnnnnmml.
onnnnmmmmmmmmmlll
.....kkkkkkkkkk..
.........1111110.
........0r11110..
........0s1110...
.........q110....
..0110...........
..00.............
""")
DOCKER_BODY = grid_rows("""
...hhiihhg....
ghihdchhhdcggf
hiihdchhhdcggf
hihhZchhhZcggf
hihddddcccccgf
hhhdedddccccgf
hhhdedbbbbccgf
hhgdedbccbccgf
ghgdddbbbbccgf
.dddddcccccccb
.deedddccccccb
.deeddccbcccbb
.dedddcb.cccbb
""")
DOCKER_BODY_BACK = grid_rows("""
...hhiihhg....
ghihdchhhdcggf
hiihddchdcbggf
hihhhddcdchggf
hihhhhdcchhggf
hhhhhddcdcgggf
hhhhddchcdcggf
hhgddddccccdgf
ghddddddccccbf
.dddddddcccccb
.deebbbbcbbbbb
.dedcccbbcccbb
.ddddccb.bccbb
""")
DOCKER_BODY_SIDE = grid_rows("""
...hhihhg...
..hihdchhgg.
.hiihdchhggf
.hihhdchhggf
.hihhZchhggf
dddddddchggf
deeddddcchgf
deedddccccgf
deedddccccbf
.dddddccccbb
.deeddccccbb
.deeddcccbbb
.dedddcccbb.
""")

DOCKER = {
    "ramps": {
        "0": ramp("#0c0a1a #1d1828 #372c3c #55465a #7a6a80"),
        "5": CYAN,
        "a": ramp("#14264e #23457e #3a6bb0 #6296d6 #a2c6f2"),
        "f": ramp("#4a1a26 #86302c #c2523a #e98354 #ffb98a"),
        "k": ramp("#6e4320 #b07a1e #f0b823 #ffdc4e #fff3b0"),
        "p": skin(SKIN_DARK),
        "u": ramp("#1c1524 #35272f #594340 #846754 #b0917a"),
        "A": ramp("#14264e #23457e #3a6bb0 #6296d6 #a2c6f2"),
        "F": ramp("#5a4a4a #8f7a66 #c9b48c #efe0b8 #fffbe6"),
    },
    "inks": {"Y": rgba("#4a2a1a"), "Z": GOLD[3]},
    "chin": 16, "shoulder": 18, "hip": 30, "boot": 2, "elbows": (11, 11), "broad": True,
    "sleeve": "f", "cut": 3, "glove": "F",
    "eyes": (["XX", "WX", "XY"], ["XX", "WX", "XY"]), "lids": (["XX", ".."], ["XX", ".."]),
    "hair": ((DOCKER_HAIR, 7, 1), (DOCKER_HAIR_BACK, 7, 1), (DOCKER_HAIR_SIDE, 7, 1)),
    "body": ((DOCKER_BODY, 9, 18), (DOCKER_BODY_BACK, 9, 18), (DOCKER_BODY_SIDE, 10, 18)),
}

# ---------------------------------------------------------------- Passante à la visière

PASSANTE_HAIR = grid_rows("""
.....122221.....
...1233332211...
..123443332211..
.12344333322211.
.12343333222211.
1234333332222111
1233333322222111
1233232322222111
12321221212.2111
122...........11
vJ9988877GGHHHIu
vW9888777GGGHHIu
122...........11
122...........11
.12..........11.
.1............1.
""")
PASSANTE_HAIR_BACK = grid_rows("""
.....122221.....
...1233332211...
..123443332211..
.12344333322211.
.12343333222211.
1234333332222111
1233333322222111
1233232322222111
1233232322222111
1233232322221111
HGvvvvuuuuuuuu78
1233232222221111
1223222222221111
1222222222211111
.12222222111111.
..111111111111..
""")
PASSANTE_HAIR_SIDE = grid_rows("""
.....122221.....
...1233332211...
..123443332211..
.12344333322211.
.12344333222211.
1234433332222111
1234333332222111
1233333322222111
.122322322222111
..1..23222222111
J99887vuuuuuuuuu
W98877vuuuuuuuuu
......2222222111
......1222222111
......1222221111
.......12211111.
""")
PASSANTE_BODY = grid_rows("""
...ddeddcccb..
..ddedXXdccbb.
cdeedddXdcccbb
deeddddXdcccbb
deedcddXdccbba
deedcddXdccbba
deeddddXdccbba
dedddddXdccbba
kkkkkkloolkkkk
deddcddXdccbba
deddcddXdccbba
deddcddXdcdbba
dedccddXdcdbba
dedccddXccdbba
dedccddXccdbba
ddcccddXccbbba
ddcccddXccbbba
.bbbbbbXbbbbb.
""")
PASSANTE_BODY_BACK = grid_rows("""
...ddddddccb..
..ddeddddccbb.
cdeeddddddccbb
deeddddddcccbb
deedddddddccba
deedddddddccba
deeddddddccbba
deddddddddcbba
kkkkkkkkkkkkkk
deddddcddccbba
deddddcddccbba
dedcddcddcdbba
dedcddcddcdbba
dedcddbcdcdbba
dedcddbcdcdbba
ddccddbcdccbba
ddccddbcdccbba
.bbbbbbbbbbbb.
""")
PASSANTE_BODY_SIDE = grid_rows("""
..dddeddc...
..Xddeddccb.
.dXdeedddccb
.dXdeedddccb
.dXdeeddccbb
.dXdeeddccbb
.dXddeddccba
.dXddeddccba
.kolkkkkkkkk
.dXddeddccba
.dXddeddccba
ddXddeddccba
ddXdddddccba
ddXddddcccba
ddXddddcccbb
ddXddddcccbb
ddXdddccccbb
.bXbbbbbbbb.
""")


def passante_hold(p):
    """Lueur de la visière sur les joues et dans la nuit ; elle clignote quand les yeux seraient fermés."""
    if p.view == BACK:
        return
    y = 11.5 + p.bob
    if p.frame == BLINK:
        p.draw(["7777776GGGGGG"[:14 if p.view == FRONT else 6]], 9 if p.view == FRONT else 8, 11)
    for x, color in ((11, CYAN[3]), (21, MAGENTA[2])) if p.view == FRONT else ((9, CYAN[3]),):
        tint_near(p.img, x, y + 1.5, 5.0, color, 0.4)
        p.glows.append((x, y, 7.0, color, 80))


PASSANTE = {
    "ramps": {
        "0": ramp("#0a0a1e #17162f #29284f #45447c #7674ba"),
        "5": CYAN,
        "a": ramp("#2a1a5c #45309a #6b4bd0 #9a7ff4 #d3c6ff"),
        "k": ramp("#17142c #29254a #453f70 #8f86c8 #e6e0ff"),
        "p": skin(ramp("#a8705f #dba58c #f8d9c0")),
        "u": ramp("#14122a #26234a #423d70 #645e9a #9189c8"),
        "A": ramp("#14122a #26234a #423d70 #645e9a #9189c8"),
        "F": MAGENTA,
    },
    "inks": {"X": rgba("#2a1a5c"), "R": rgba("#d23a72")},
    "chin": 16, "shoulder": 18, "hip": 31, "boot": 5, "slim": True, "hem": 9, "elbows": (10, 10), "rim": MAGENTA[2],
    "eyes": ([""], [""]), "lids": ([""], [""]),
    "mouth": ["RR"],
    "hair": ((PASSANTE_HAIR, 8, 1), (PASSANTE_HAIR_BACK, 8, 1), (PASSANTE_HAIR_SIDE, 8, 1)),
    "body": ((PASSANTE_BODY, 9, 17), (PASSANTE_BODY_BACK, 9, 17), (PASSANTE_BODY_SIDE, 10, 17)),
    "hold": passante_hold,
}

# ---------------------------------------------------------------- Passant au téléphone

PASSANT_HAIR = grid_rows("""
................
.....2333322....
...12344333221..
..1234443333221.
..1244433332221.
..1343333322221.
..13322222222211
..12.........211
..12..........1.
..1...........1.
..1...........0.
""")
PASSANT_HAIR_BACK = grid_rows("""
................
.....2333322....
...12344333221..
..1234443333221.
..1244433332221.
..1343333322221.
..13333332222211
..1333332322211.
..1233232322211.
..1232232322111.
..0122221222111.
...01211221110..
....011111110...
.....qrrrqq.....
.....qrrrqq.....
""")
PASSANT_HAIR_SIDE = grid_rows("""
................
....2333322.....
..123444332221..
.12344433332221.
.12444333322221.
.13443332222221.
.12222222222221.
.......12222211.
........1222111.
........r122111.
........s12111..
........q1111...
..........10....
""")
PASSANT_BODY = grid_rows("""
....iTTih...
cddeiTTidccb
deedciTidccb
deedciTiccbb
dedccbTbccba
dedcccbcccba
deddccZcccba
dddcccccbcba
ddbbccZcbbba
ddccccccccba
ddcccbbcccba
.bbbb..bbba.
""")
PASSANT_BODY_BACK = grid_rows("""
....iiiih...
cddeddddcccb
deeddddccccb
deedddcccccb
dedddcbcccba
dedddcbcccba
dedddcbcccba
ddddccbcccba
ddddccbcccba
ddddccbcccba
dddcccbcccba
.bbbbb.bbba.
""")
PASSANT_BODY_SIDE = grid_rows("""
...iihh...
..Tiddccb.
.dTiddcccb
.dTedddccb
ddcedddccb
ddcedddccb
ddceddccbb
ddcdddccbb
.dcbbbccba
.dcdddccba
.ddcddccba
..bbbbbba.
""")
PHONE = grid_rows("FFFF F99F F98F F88F FFFF")


def passant_hold(p):
    """Le téléphone éclaire son visage par en dessous, même en marchant."""
    if p.view == BACK:
        return
    x, y = p.hands[False]
    p.draw(PHONE, x - 1, y - 5, shadow=0.0)
    tint_near(p.img, x + 1, y - 7, 9.0, CYAN[4], 0.5)
    p.glows.append((x + 1.0, y - 3.0, 6.0, CYAN[3], 90))


PASSANT = {
    "ramps": {
        "0": ramp("#1a1830 #322f4c #55506f #7f7a9a #b0abc6"),
        "5": CYAN,
        "a": ramp("#20233f #3a3f62 #5c6288 #868db3 #b9bfdd"),
        "f": ramp("#4a4c78 #858bb6 #bcc2e0 #f4f6ff #ffffff"),
        "p": skin(ramp("#a06a58 #cf9a80 #f0c8a8")),
        "u": ramp("#120f20 #241f34 #3f384e #655c76 #9489a4"),
        "A": ramp("#1a1c35 #2f3354 #4a5076 #6c739a #9aa1c6"),
        "F": ramp("#12142a"),
    },
    "inks": {"T": rgba("#b3203f"), "Z": rgba("#e6e0ff")},
    "chin": 16, "shoulder": 18, "hip": 29, "busy": "right", "bent": True,
    "eyes": (["qqq", "XXX"], ["qqq", "XXX"]),
    "hair": ((PASSANT_HAIR, 8, 1), (PASSANT_HAIR_BACK, 8, 1), (PASSANT_HAIR_SIDE, 8, 1)),
    "body": ((PASSANT_BODY, 10, 18), (PASSANT_BODY_BACK, 10, 18), (PASSANT_BODY_SIDE, 11, 18)),
    "hold": passant_hold,
}

# ---------------------------------------------------------------- Gamin en ciré grenouille

GAMIN_HOOD = grid_rows("""
...bccb....bccb...
..bWWWcb..bWWWcb..
..cWXXWb..cWXXWb..
..cWXXWcddcWXXWb..
..bcWWddddddWWcb..
...ceeedddddccb...
..ceeedXddXdcccb..
.ceeddddddddcccbb.
.cedcb111121bccbb.
.cdc.12.112.1.bcb.
.cdc..........bcb.
.cdc..........bcb.
.cdc..........bcb.
.cdc..........bcb.
.bcc..........bbb.
..ccb........bbb..
...ccbb....bbbb...
""")
GAMIN_HOOD_BACK = grid_rows("""
...bccb....bccb...
..bcdccb..bcdccb..
..cdddcb..cddccb..
..cddccccccddccb..
..bcccddddddcccb..
...ceeedddddccb...
..ceeeddddddcccb..
.ceeedddddddcccbb.
.ceedddddddddccbb.
.ceeddddddddcccbb.
.cedddddddddcccbb.
.cedddddddddcccbb.
.cdddddddddccccbb.
.cddddddddcccccbb.
.bcddddddcccccbbb.
..bcccccccccbbbb..
...bbbccccbbbbb...
""")
GAMIN_HOOD_SIDE = grid_rows("""
......bccb.......
.....bWWWcb......
.....WXXWdb......
.....WXXWdcb.....
....ccWWdddccb...
...ceeedddddccb..
..ceeedddddddccb.
..eedddddddddccb.
.21bcddddddddccbb
.1..cdddddddcccbb
.....cddddddcccbb
.....cddddddcccbb
......cdddddcccbb
......cddddccccbb
......cdddccccbb.
.......cccccbbbb.
........bbbbbb...
""")
GAMIN_BODY = grid_rows("""
...bccccbb..
cdeedddcccbb
deedddZdcccb
deeddddccccb
deedddZdcccb
dedddddcccbb
dedbbddbbcbb
ddddddcccccb
.bbbbbbbbbb.
""")
GAMIN_BODY_BACK = grid_rows("""
...bccccbb..
cdeedddcccbb
deeddddccccb
deeddddccccb
deeddddccccb
deddddcccccb
dedddddccbcb
dddddddccccb
.bbbbbbbbbb.
""")
GAMIN_BODY_SIDE = grid_rows("""
...bcccb..
..ceddccb.
.ceeddccb.
.Zeedddccb
.deedddccb
.Zeddddccb
.deddddccb
.ddddcccbb
..bbbbbbb.
""")

GAMIN = {
    "ramps": {
        "0": ramp("#24172c #452730 #693a31 #8e5a3d #b9845a"),
        "a": ramp("#0f3d38 #1b6f4a #37ad55 #7be06a #d6ffb4"),
        "p": skin(SKIN_LIGHT),
        "u": ramp("#7a4a1c #c98a1e #ffd02e #fff08a #ffffff"),
        "A": ramp("#1b2a5a #2c478c #4a70c4 #7fa4ea #b9d2ff"),
    },
    "inks": {"Y": rgba("#3f6f4a"), "Z": rgba("#ffd83e"), "R": rgba("#d8605a")},
    "chin": 27, "shoulder": 28, "hip": 35, "boot": 2, "slim": True, "tread": 2, "arm": 5, "elbows": (8, 8), "hem": 6,
    "eyes": (["WX", "XX", "XY"], ["WX", "XX", "XY"]),
    "mouth": ["RR"],
    "hair": ((GAMIN_HOOD, 7, 11), (GAMIN_HOOD_BACK, 7, 11), (GAMIN_HOOD_SIDE, 7, 11)),
    "body": ((GAMIN_BODY, 10, 28), (GAMIN_BODY_BACK, 10, 28), (GAMIN_BODY_SIDE, 11, 28)),
}

# ---------------------------------------------------------------- Vigile HELIA

VIGILE_HELMET = grid_rows("""
......deeddc......
....deeeedddcc....
...deeeeddddccc...
..deeeeddddddccb..
..deeedddddddccb..
.deeeddddddddcccb.
.deeXXXXXXXXXXccb.
.dXXlnmllkkkkkXXb.
.dXlnmllkkkkkkkXb.
.dXhijjjjjjjiihXb.
.dXkllkkkkkkkkkXb.
.deXXkkkkkkkkXXcb.
.ddedXXXXXXXXccbb.
..dddddddcccccbb..
...cdddhhhccccb...
....bccccccbbb....
""")
VIGILE_HELMET_BACK = grid_rows("""
......deeddc......
....deeeedddcc....
...deeeeddddccc...
..deeeeddddddccb..
..deeedddddddccb..
.deeeddddddddcccb.
.deeeddddddddcccb.
.deeeddddddddcccb.
.deedddddddddcccb.
.ghhhhhiihhhhgggf.
.deedddddddddcccb.
.ddeddddddddccccb.
.cddddddddddcccbb.
..cddddddddccccb..
...cddXXXXXXccb...
....bXkkllkkXb....
""")
VIGILE_HELMET_SIDE = grid_rows("""
.....deeeddc.....
...deeeeddddcc...
..deeeeddddddcc..
.deeeeddddddccc..
.deeedddddddccbb.
.deeedddddddccbb.
.XXXXXXdddddcccb.
XlnmlkkXdddddccbb
XnmlkkkXdihddccbb
XjjjiihXdhgddccbb
XmlkkkkXdddddccbb
.XkkkkXdddddcccb.
..XXXXddddddcccb.
..ddddddddcccbb..
...hhhddcccccb...
....cccccccbb....
""")
VIGILE_BODY = grid_rows("""
...kkklllkkkk...
.deeeeddddddccb.
deehdddiidddhccb
deeddhdiiddhcccb
deeeddijjiddcccb
deehiijjjjiihccb
.deddijjjjiddcb.
.ghhhhhhhhhhhgg.
..ddedddddcccb..
..kklkkkkkkllk..
..klkklllkklkk..
..ghhhhjjhhhgg..
.deedkl..lkdccb.
.deedk....kdccb.
""")
VIGILE_BODY_BACK = grid_rows("""
...kkklllkkkk...
.deeeeddddddccb.
deeeedddddddcccb
deeedddddddddccb
deeedklllkkkdccb
deeedkhjjihkdccb
.deedklllkkkdcb.
.ddeedddddddccb.
..ddedddddcccb..
..kklkkkkkkllk..
..klkklllkklkk..
..ghhhhhhhhhgg..
.deeddddcccdccb.
.deeddk..kcdccb.
""")
VIGILE_BODY_SIDE = grid_rows("""
...kkllkk...
.deeeddddcb.
deeeeddddccb
hdeeeddddccb
jhdeeddddccb
jideeddddccb
jideedddccb.
hhhhhhhhggg.
..deedddccb.
..kklkkkllk.
..klkkllkkk.
.ghhjhhhhgg.
.deeedddcccb
.deedd.dccb.
""")

VIGILE = {
    "ramps": {
        "a": ramp("#5f6390 #9ea3c8 #d3d7ea #f6f7fd #ffffff"),
        "f": GOLD,
        "k": ramp("#14132a #242344 #3b3a66 #5f5f94 #9092c4"),
        "p": skin(SKIN_LIGHT),
        "u": ramp("#5f6390 #9ea3c8 #d3d7ea #f6f7fd #ffffff"),
        "A": ramp("#14132a #242344 #3b3a66 #5f5f94 #9092c4"),
    },
    "inks": {"X": rgba("#1c1630"), "S": GOLD[2]},
    "chin": 16, "shoulder": 18, "hip": 30, "boot": 5, "elbows": (11, 11), "broad": True,
    "sleeve": "a", "cut": 4, "bare": "k", "glove": "k", "band": [4, "f"],
    "eyes": ([""], [""]), "lids": ([""], [""]),
    "hair": ((VIGILE_HELMET, 7, 1), (VIGILE_HELMET_BACK, 7, 1), (VIGILE_HELMET_SIDE, 7, 1)),
    "body": ((VIGILE_BODY, 8, 18), (VIGILE_BODY_BACK, 8, 18), (VIGILE_BODY_SIDE, 10, 18)),
}

# ---------------------------------------------------------------- Infirmier

INFIRMIER_HAIR = grid_rows("""
......dddd......
....deeedddc....
...deeeddddccc..
..deeedddddcccb.
..deedddddcccbb.
.ddeddddddccccbb
.dddddddddccccbb
.bbbbbbbbbbbbbba
.12..........11.
.1............1.
.1............1.
.v............v.
..xxxxwwwwwwww..
..xxxwwwwwwwwv..
..vxxvvvvvwwvv..
...xxwwwwwwvv...
....vvvvvvvv....
""")
INFIRMIER_HAIR_BACK = grid_rows("""
......dddd......
....deeedddc....
...deeeddddccc..
..deeedddddcccb.
..deedddddcccbb.
.ddeddddddccccbb
.dddddddddccccbb
.bbbbbbbbbbbbbba
.12221222221111.
.12211222121111.
.11211221121110.
.v111111111111v.
..0111111111100.
...00111111000..
.....qrrrqq.....
""")
INFIRMIER_HAIR_SIDE = grid_rows("""
......ddddd.....
....deeedddcc...
...deeeddddccc..
..deeedddddcccb.
.ddeedddddccccb.
.ddeddddddccccbb
.dddddddddccccbb
.bbbbbbbbbbbbbba
......1222211111
.......1221111..
........r12111..
.....vvvs1111...
xxxxwwv.q111....
xxxwwwwv.11.....
vvvwwwwv........
.xwwwwv.........
..vvvv..........
""")
INFIRMIER_BODY = grid_rows("""
...dssssc...
cddeedsddccb
deeeddcdcccb
deedddddcccb
deeddddWWWcb
deeddddwRwcb
deedddddcccb
deedddddcccb
dedddddcccbb
dedbbbdbbbcb
dedddddcccbb
dedddcdcccbb
.bbbbb.bbbb.
""")
INFIRMIER_BODY_BACK = grid_rows("""
...cbbbbb...
cddeddddcccb
deeedddddccb
deeddddddccb
deeddddddccb
deedddddcccb
deedddddcccb
dedddddcccbb
dddddddcccbb
cbbbbbbbbbba
dedddddcccbb
dedddcdcccbb
.bbbbb.bbbb.
""")
INFIRMIER_BODY_SIDE = grid_rows("""
...sddcb..
..deeddccb
.deeeddccb
.deeeddccb
.deeddcccb
.deeddcccb
.deeddccbb
.deeddccbb
.dedddccbb
.dbbbdccbb
.dedddccbb
.ddddcccbb
..bbbbbbb.
""")

INFIRMIER = {
    "ramps": {
        "0": ramp("#120f20 #2a2032 #453346 #6d566a #9a8296"),
        "a": ramp("#0a4456 #118294 #1fbfc4 #6cead9 #d2fff2"),
        "p": skin(SKIN_MEDIUM),
        "u": ramp("#6d7aa6 #aab6da #dfe7fb #ffffff #ffffff"),
        "A": ramp("#0a3448 #0f6478 #1896a4 #46c8c4 #a4f4e6"),
    },
    "inks": {"Y": rgba("#5a3324"), "R": RED[2]},
    "chin": 16, "shoulder": 18, "hip": 30, "sleeve": "a", "cut": 3,
    "eyes": (["XX", "WX", "XY"], ["XX", "WX", "XY"]), "lids": (["XX", ".."], ["XX", ".."]),
    "hair": ((INFIRMIER_HAIR, 8, 1), (INFIRMIER_HAIR_BACK, 8, 1), (INFIRMIER_HAIR_SIDE, 8, 1)),
    "body": ((INFIRMIER_BODY, 10, 18), (INFIRMIER_BODY_BACK, 10, 18), (INFIRMIER_BODY_SIDE, 11, 18)),
}

# ---------------------------------------------------------------- Prêtre des serveurs

PRETRE_HAIR = grid_rows("""
.....ttsssr.....
...tttssssrrr...
..ttttsssssrrr..
..tttsssssssrr..
.3ttssssssssrr2.
.34sssssssssr22.
.342........1221
.343........1221
.332........1221
.332.11..11.121.
..32........12..
..2..........1..
""")
PRETRE_HAIR_BACK = grid_rows("""
.....ttsssr.....
...tttssssrrr...
..ttttsssssrrr..
..tttsssssssrr..
.3ttsssssssrr22.
.344sssssssr2221
.344333332222221
.343433323222221
.333433323222221
.23323332322221.
.2332323232221..
..23222222211...
...1122122211...
.....qrrrqq.....
.....qrrrqq.....
""")
PRETRE_HAIR_SIDE = grid_rows("""
....ttsssrr.....
..tttssssrrrr...
.ttttsssssrrrr..
.tttssssssssrr2.
.ttsssssssssr22.
.tss..ss3333322.
.......334333222
........34333222
.11....r3433222.
.......s333222..
.......q22222...
..........11....
""")
PRETRE_BODY = grid_rows("""
...89999887...
..cdeddddccb..
cdeedcYddcccbb
deedddcddcccbb
deeddcYdcccbba
deedddcdcccbba
deeddcYdccbbba
dedddccdccbbba
dedddcYdccbbba
hhhhhhhggggggf
ggggggfffffff.
dedddcYdccbbba
dedcddcdcbcbba
dedcddYdcbcbba
dedcddcdcbcbba
dedcddYdcbccba
dedcdccdcbccba
ddccdcYdbcccba
ddccdccdbcccba
cdccdcYcbcccba
.bbbbbbbbbbba.
""")
PRETRE_BODY_BACK = grid_rows("""
...6888877....
..cddddddccb..
cdeeddddddccbb
deedddddddccbb
deeddddddcccba
deeddddddcccba
deedddddddcbba
deddddddddcbba
dedddddddccbba
hhhhhhhggggggf
ggggggfffffff.
dedddcddccbbba
dedcddcdcbcbba
dedcddcdcbcbba
dedcddcdcbcbba
dedcddcdcbccba
dedcdccdcbccba
ddccdccdbcccba
ddccdccdbcccba
cdccdcccbcccba
.bbbbbbbbbbba.
""")
PRETRE_BODY_SIDE = grid_rows("""
...9988877..
..Yddeddcb..
.dcdeedddcb.
.Ycdeedddccb
.dcdeedddccb
.Ycdeedddcbb
.dcdeedddcbb
.Ycddeddccbb
.dcddeddccbb
hhhhhhggggff
gggggggfffff
.Ycddeddccba
.dcddeddccba
dYcddeddcbba
ddcddeddcbba
dYcddedccbba
ddcddddccbba
dYcddddcbcba
ddcddddcbcba
ccccdddcbcba
.bbbbbbbbbb.
""")
KEYS = grid_rows(".nn. n..n .nn. o.on oo.n .o..")


def pretre_hold(p):
    """Col lumineux et trousseau de clés à la ceinture, qui tinte à chaque pas."""
    collar = {FRONT: (12, "899999887"), BACK: (12, "788888776")}.get(p.view, (11, "99999887"))
    p.draw([collar[1], collar[1].replace("9", "8")], collar[0], 16, dy=p.bob)
    p.glows.append((15.5, 17.5 + p.bob, 8.0, CYAN[3], 130))
    if p.view != BACK:
        tint_near(p.img, 15 if p.view == FRONT else 12, 17 + p.bob, 5.0, CYAN[3], 0.35)
        swing = {0: -1, 2: 1}.get(p.beat, 0)
        p.draw(KEYS, (19 if p.view == FRONT else 13) + swing, 28 + p.bob)


PRETRE = {
    "ramps": {
        "0": ramp("#4a4866 #77749a #a5a3c4 #d0cfe4 #f2f1fa"),
        "5": CYAN,
        "a": ramp("#0c0b1c #191730 #292650 #423e74 #736ea8"),
        "f": VIOLET,
        "k": ramp("#4a3a2a #7a5a34 #b98a44 #e6c06a #fff0b8"),
        "p": skin(ramp("#9c6a5c #cc9a86 #efcdb8")),
        "u": ramp("#120f20 #241f34 #3f384e #655c76 #9489a4"),
        "A": ramp("#0c0b1c #191730 #292650 #423e74 #736ea8"),
    },
    "inks": {"Y": rgba("#8f86c8")},
    "chin": 15, "shoulder": 18, "hip": 37, "slim": True, "hem": 11, "tread": 1, "elbows": (10, 10), "arm": 9,
    "eyes": (["XX", "XX"], ["XX", "XX"]),
    "hair": ((PRETRE_HAIR, 8, 2), (PRETRE_HAIR_BACK, 8, 2), (PRETRE_HAIR_SIDE, 8, 2)),
    "body": ((PRETRE_BODY, 9, 17), (PRETRE_BODY_BACK, 9, 17), (PRETRE_BODY_SIDE, 10, 17)),
    "hold": pretre_hold,
}

# ---------------------------------------------------------------- Nocturne

NOCTURNE_MASK = grid_rows("""
...XXXXXX...
.XXIIIIHHXX.
.XIIJI8HHHX.
XIXXXI8XXXGX
XX88XIHX88XX
XX77XIHX77XX
XIXXIIHHXXGX
XIJ8IJHHHGGX
.XI8IIJHHGX.
..XXIIJHXX..
....XIJGX...
....XIIGX...
.....XHFX...
......GF....
""")
NOCTURNE_MASK_SIDE = grid_rows("""
.........XXXXX..
.......XXIIIHHX.
......XIIJJ8HHHX
.....XIXXXII8HHX
...XXXXX88XIHHGX
.XXIIIXX77XI8HGX
XIIJIIIXXXI8HGGX
XIIIHHHHIIIHHGX.
XIHGXXXXXHHHGGX.
XHGX....XXHGGX..
XGX.......XXX...
.X..............
""")
# Rangées de plumes du manteau, du sol aux épaules : haut, bas, demi-largeur aux attaches puis aux pointes, nombre.
PLUMAGE = (
    (29, 40.8, 7.4, 9.6, 6), (24.5, 35.5, 6.4, 8.8, 5), (20, 30.5, 5.8, 8.0, 4), (16.5, 25.5, 3.6, 6.6, 3),
)
PLUMAGE_SIDE = (
    (29, 40.8, 4.6, 7.2, 4), (24.5, 35.5, 4.2, 6.2, 4), (20, 30.5, 3.6, 5.4, 3), (16.5, 25.5, 2.2, 4.2, 2),
)
# Crinière : angle en degrés et longueur de chaque plume, les dernières passent devant.
MANE = (
    (172, 11.6), (8, 11.6), (148, 12.4), (32, 12.4), (125, 12.6), (55, 12.6), (104, 11.2), (76, 11.2), (90, 11.5),
)
MANE_SIDE = ((-22, 9.5), (0, 11.5), (20, 12.6), (39, 12.8), (58, 12), (78, 10.6), (99, 9.6), (120, 8.6))
CLOAK_CRACKS = {
    FRONT: [[(9, 24), (11, 27), (10, 30), (12, 34)], [(21, 26), (20, 29), (22, 32)]],
    BACK: [[(12, 23), (14, 27), (13, 31), (15, 35)], [(20, 25), (18, 29), (19, 32)]],
    LEFT: [[(13, 24), (15, 28), (14, 32), (16, 35)], [(20, 27), (22, 31)]],
}


def plumage(p):
    """Manteau de longues plumes : les rangées du bas traînent derrière lui, celles de droite restent dans l'ombre."""
    flat = p.view in (FRONT, BACK)
    trail = 0 if p.beat is None else (-1, 0, 1, 0)[p.beat] if flat else 1
    ripple = (0, 0.4, 0, 0, 0.4, 0.7, 0.4, 0)[p.frame]
    for row, (top, low, near, far, count) in enumerate(PLUMAGE if flat else PLUMAGE_SIDE):
        for i in sorted(range(count), key=lambda i: -abs(2 * i - count + 1)):
            u = 2 * i / (count - 1) - 1
            x0 = 16.2 + u * near
            x1 = 16.2 + u * far + (trail * 2 + (-ripple if i % 2 else ripple)) * (3 - row) / 3
            y1 = low - (abs(u) * 1.5 if row else i % 2)
            quill = [(x0, top), (x0 * 0.4 + x1 * 0.6, top + (low - top) * 0.6), (x1, y1)]
            p.put(p.limb(quill, 7.4, 1.0, "0"), dim=max(0.0, u * 0.34), line="1")


def mane(p):
    """Plumes dressées en couronne autour du masque ; elles frémissent quand il bouge."""
    flat = p.view in (FRONT, BACK)
    cx, cy = (16, 12.5 + p.bob) if flat else (17, 12 + p.bob)
    sway = (0, 1.5, 0, 3, 0, -3, 0, 0)[p.frame]
    for angle, length in MANE if flat else MANE_SIDE:
        ux, uy = math.cos(math.radians(angle + sway)), -math.sin(math.radians(angle + sway))
        quill = [(cx + ux * r, cy + uy * r) for r in (2, length * 0.6, length)]
        p.put(p.limb(quill, 6.4, 0.9, "0"), dim=max(0.0, ux * 0.25), line="0")


def crack(p, pts):
    """Fissure d'aube : cœur presque blanc, braise orangée sur les plumes voisines."""
    line = p.blank()
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        draw_line_px(line, x0, y0, x1, y1, GOLD[4 if (x0 + y0) % 2 else 3])
    lit, px = line.load(), p.img.load()
    for y in range(1, FH - 1):
        for x in range(1, FW - 1):
            if lit[x, y][3] or px[x, y][3] < 200:
                continue
            if any(lit[x + dx, y + dy][3] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                px[x, y] = lerp_color(px[x, y], GOLD[2], 0.38)
    p.img.alpha_composite(line)


def nocturne_draw(p):
    """Il ne marche pas : le manteau glisse, seules les plumes traînent."""
    flat = p.view in (FRONT, BACK)
    plumage(p)
    for pts in CLOAK_CRACKS[min(p.view, LEFT)]:
        crack(p, pts)
    if p.frame == GESTURE:
        side = 1 if p.view == BACK else -1
        raised = [(16 + side * 7, 21), (16 + side * 10, 21.5), (16 + side * 10.6, 17)]
        pts = raised if flat else [(14, 23), (9, 26), (4.5, 24.5)]
        p.put(p.limb(pts, 5.0, 3.6, "0"), line="0")
        p.draw(["J.J.J", "IHIHI", ".IHG."], round(pts[2][0]) - 2, round(pts[2][1]) - 3)
    mane(p)
    if p.view == BACK:
        return
    lines, x, y, eyes = (NOCTURNE_MASK, 10, 7, (13, 19)) if flat else (NOCTURNE_MASK_SIDE, 3, 6, (12,))
    if p.frame == BLINK:
        lines = [r.replace("88", "XX").replace("77", "66") for r in lines]
    p.draw(lines, x, y, dy=p.bob)
    if p.frame != BLINK:
        for ex in eyes:
            tint_near(p.img, ex, y + 5 + p.bob, 3.2, GOLD[2], 0.35)


NOCTURNE = {
    "ramps": {
        "0": ramp("#141a38 #263062 #3b4a8c #5d71c0 #98a6f6"),
        "5": GOLD,
        "F": ramp("#6f6458 #a89c8a #d6ccba #f3ecde #ffffff"),
        "v": ramp("#0f1228"),
    },
    "inks": {"X": rgba("#04050b")},
    "draw": nocturne_draw,
}

# ---------------------------------------------------------------- Photon, le chat

CAT_HEAD = grid_rows("""
.3........2.
.43......22.
.3N3....2N2.
.3N333332N1.
433313313321
433313313322
3GXG3333GXG2
3GXG3NN3GXG1
.23WWXXWW32.
..2WWWWWw1..
..78899887..
""")
CAT_HEAD_BACK = grid_rows("""
.3........2.
.43......22.
.333....221.
.3433113321.
433331133321
433331133322
133331133321
313333333312
.2313333122.
..22222211..
..66777766..
""")
CAT_HEAD_SIDE = grid_rows("""
...3...2...
...43.22...
...4N3N21..
..43333321.
.4331331321
.33GX333321
W33GX333221
NWW33331221
WWX3333321.
.wWW33321..
...7889987.
""")
CAT_SIT = grid_rows("""
..3WWWWWW21.
.33WWWWWW321
.342WWWW2321
.3432WW23321
.33W2112W221
..WWw..WWw..
""")
CAT_SIT_BACK = grid_rows("""
...3331132..
..343113321.
.31333113312
.33133113122
.33313331221
..332222221.
""")
CAT_SIT_SIDE = grid_rows("""
3WW3321.....
WWW33321....
WW3331321...
3W33313321..
.W3321343321
.W32.3433321
WWw.WWWw3221
""")
CAT_WALK = grid_rows("""
...3WWWW2...
..33WWWW21..
""")
CAT_WALK_BACK = grid_rows("""
.3433113321.
.3133113312.
.3313113122.
..33333221..
""")
CAT_WALK_SIDE = grid_rows("""
...333333333..
.3343133133321
33333133133321
W3333313313221
WW33333332221.
.WW222222211..
""")
# Patte : coude puis bout, relatifs à l'épaule ou à la hanche.
CAT_LEG = {
    "stand": ((0.4, 2.4), (0.0, 5.0)), "fwd": ((-1.2, 2.4), (-2.8, 5.0)),
    "rear": ((1.4, 2.4), (3.0, 5.0)), "lift": ((-1.6, 2.0), (-0.4, 3.6)),
}
# Allure croisée : (avant proche, arrière proche, avant lointaine, arrière lointaine) par temps de marche.
CAT_GAIT = (
    ("fwd", "rear", "rear", "fwd"), ("stand", "lift", "lift", "stand"),
    ("rear", "fwd", "fwd", "rear"), ("lift", "stand", "stand", "lift"),
)


def cat_head(p, x, y):
    """Tête du chat ; paupières closes, ses deux lignes d'yeux deviennent du poil puis un trait."""
    lines = list({FRONT: CAT_HEAD, BACK: CAT_HEAD_BACK}.get(p.view, CAT_HEAD_SIDE))
    if p.frame == BLINK:
        top = 6 if p.view == FRONT else 5
        lines[top] = lines[top].replace("G", "3").replace("X", "3")
        lines[top + 1] = lines[top + 1].replace("G", "X")
    p.draw(lines, x, y)


def cat_leg_side(p, x, state, dim=0.0):
    """Une patte de profil, épaule ou hanche en `x`."""
    knee, paw = CAT_LEG[state]
    leg = p.limb([(x, 34), (x + knee[0], 34 + knee[1]), (x + paw[0], 34 + paw[1])], 3.4, 2.4, "0")
    leg.alpha_composite(p.grid(["WWw"], round(x + paw[0]) - 2, round(35 + paw[1])))
    p.put(leg, dim=dim)


def cat_leg_flat(p, x, lift, dim=0.0):
    """Une patte vue de face ou de dos, plus courte quand elle se lève."""
    rows = ["321", "321", "321", "WWw"][lift:]
    p.put(p.grid(rows, x, 41 - lift - len(rows)), dim=dim)


def cat_tail(p, pts):
    """Queue rousse à bout blanc le long d'une ligne brisée."""
    p.put(p.limb(pts, 2.8, 2.6, "0", cut=0.78, bare="a"), line="1")


def cat_sits(p, sway):
    """Assis, la queue qui bat la mesure ; il lève la patte pour réclamer."""
    if p.view == FRONT:
        cat_tail(p, [(20, 39), (23.5, 38.4), (25 + sway, 35), (24 + sway * 2, 31.5)])
        p.draw(CAT_SIT, 10, 35)
        cat_head(p, 10, 24 + p.bob)
        if p.frame == GESTURE:
            p.draw(["XMMX", ".MM."], 14, 32)
            p.put(p.limb([(11, 37), (8.6, 36), (8.2, 33.6)], 3.2, 3.0, "0"), line="1")
            p.draw(["WWW", "WNw"], 7, 31)
    elif p.view == BACK:
        p.draw(CAT_SIT_BACK, 10, 35)
        cat_head(p, 10, 24 + p.bob)
        cat_tail(p, [(16.5, 38.6), (21, 39.4), (24.5, 38.6), (26 + sway, 35.4)])
    else:
        cat_tail(p, [(20, 39.2), (24, 39.2), (26.4, 37.2), (26 + sway, 33.6)])
        p.draw(CAT_SIT_SIDE, 10, 34)
        cat_head(p, 7, 24 + p.bob)
        if p.frame == GESTURE:
            p.draw(["XM", "wM"], 8, 32)
            p.put(p.limb([(12, 36.5), (9, 37), (6.6, 35)], 3.0, 2.8, "0"), line="1")
            p.draw(["WW", "Ww"], 5, 33)


def cat_walks(p):
    """Pas croisé, queue dressée."""
    gait, step = CAT_GAIT[p.beat], p.beat % 2
    dy = -1 if step else 0
    if p.view in (LEFT, RIGHT):
        cat_leg_side(p, 12.4, gait[2], 0.3)
        cat_leg_side(p, 21.4, gait[3], 0.3)
        cat_tail(p, [(22.5, 32 + dy), (25.4, 30), (26.4, 27), (25.4 + step, 23.6)])
        p.draw(CAT_WALK_SIDE, 10, 30, dy=dy)
        cat_leg_side(p, 12.6, gait[0])
        cat_leg_side(p, 20.8, gait[1])
        cat_head(p, 4, 23 - dy)
        return
    lifts = {0: (0, 2), 1: (0, 1), 2: (2, 0), 3: (1, 0)}[p.beat]
    side = (-1, 0, 1, 0)[p.beat]
    if p.view == FRONT:
        cat_tail(p, [(18, 34), (20.6, 30), (21.6 + side, 26), (20.4 + side * 2, 22.6)])
        for x, lift in zip((11, 18), lifts[::-1]):
            cat_leg_flat(p, x, lift, 0.35)
        for x, lift in zip((12, 17), lifts):
            cat_leg_flat(p, x, lift)
        p.draw(CAT_WALK, 10, 36, dy=dy)
        cat_head(p, 10, 25 + dy)
    else:
        cat_head(p, 10, 23 + dy)
        for x, lift in zip((11, 18), lifts):
            cat_leg_flat(p, x, lift)
        p.draw(CAT_WALK_BACK, 10, 34)
        cat_tail(p, [(18, 35.4), (22.4, 33.6), (25 + side * 0.6, 29), (24 + side, 24.6)])


def photon_draw(p):
    """Assis quand il attend, sur ses quatre pattes quand il suit ; le collier éclaire le poitrail."""
    if p.beat is None:
        cat_sits(p, (0, 1, 0)[p.frame % 3])
    else:
        cat_walks(p)
    x, y = {FRONT: (15.5, 34.5), BACK: (15.5, 34.0)}.get(p.view, (13, 34.0))
    tint_near(p.img, x, y + 1, 4.0, CYAN[3], 0.2)
    p.glows.append((x, y, 6.0, CYAN[3], 120))


PHOTON = {
    "ramps": {
        "0": ramp("#7a3526 #c4682f #ee9a4f #ffc07f #ffe3bd"),
        "5": CYAN,
        "a": ramp("#a9a0b8 #d8ccd4 #f4eae4 #fffaf2 #ffffff"),
        "v": ramp("#a9a0b8"),
    },
    "inks": {"X": rgba("#241018"), "N": rgba("#f08a8a"), "G": rgba("#a4ffbe"), "W": rgba("#fff6ea"), "w": rgba("#d8c6cc")},
    "draw": photon_draw,
}

# ---------------------------------------------------------------- Rémanent, un voyageur de l'Heure Fendue

REMANENT_HAT = grid_rows("""
......2332......
....23443322....
...2344433221...
...2344333221...
...2343333221...
...2333332221...
1..XXXXXXXXXX..1
3443333333332221
..111111111111..
""")
REMANENT_HAT_BACK = grid_rows("""
......2332......
....23443322....
...2344433221...
...2344333221...
...2343333221...
...2333332221...
1..XXXXXXXXXX..1
3443333333332221
..111111111111..
...1222222211...
...1222222211...
...1122222111...
....11222111....
......qrrq......
......qrrq......
......qrrq......
......qrrq......
""")
REMANENT_HAT_SIDE = grid_rows("""
......2332......
....23443322....
...2344433221...
...2344333221...
...2343333221...
...2333332221...
1..XXXXXXXXXX..1
3443333333332221
..11111111111...
...........1221.
..........12221.
..........1221..
..........121...
""")
REMANENT_COAT = grid_rows("""
....iiXXih....
..ddeiXXhddc..
.deeediXhdccb.
deeedddXddcccb
deedddddddcccb
deedddddddcccb
deeddXddXdcccb
deedddddddcccb
deeddXddXdcccb
deedddddddcccb
deddddbdddcccb
deddddbdddcccb
deddddbdddcccb
dedddcbcddcccb
dedddcbcddcccb
.dddccbccccbb.
""")
REMANENT_COAT_BACK = grid_rows("""
....ddddcc....
..ddeedddddc..
.deeedddddccb.
deeedddddddccb
deedddddddcccb
deedddddddcccb
deedddddddcccb
deeXXXXXXXXccb
deedddddddcccb
deedddbdddcccb
deddddbdddcccb
deddddbdddcccb
deddddbdddcccb
dedddcbcddcccb
dedddcbcddcccb
.dddccbccccbb.
""")
REMANENT_COAT_SIDE = grid_rows("""
...iXddc..
..dXeeddc.
.deXeeddcb
.deedddccb
.deedddccb
.deedddccb
.dXdeddccb
.deedddccb
.dXdeddccb
.deedddccb
ddeddddccb
ddeddddccb
ddeddddccb
deeddddccb
deedddcccb
.ddddcccb.
""")
CASE = grid_rows("""
..X44X...
..X..X...
344433332
333333322
1XX33XX11
322222211
111111110
""")


def remanent_hold(p):
    """La mallette, toujours de l'autre côté de la main qui salue."""
    if p.view != RIGHT:
        x, y = p.hands[True]
        p.draw(CASE, x - 3, y, line="X")


def remanent_behind(p):
    """Tourné vers la droite, il tient la mallette du côté caché."""
    if p.view == RIGHT:
        p.draw(CASE, 6, 28 + p.bob)


def remanence(p) -> Image.Image:
    """Finition du rémanent : cœur blanc translucide, franges cyan et magenta, tranches décalées, pieds effacés."""
    src = p.img.load()
    out = p.blank()
    px = out.load()

    def solid(x, y):
        return 0 <= x < FW and src[x, y][3] > 0

    for y in range(FH):
        slip = {0: 1, 9: 2, 10: 2, 20: -1}.get((y + p.frame * 7) % 29, 0)
        fade = min(1.0, (44 - y) / 11)
        for x in range(FW):
            sx = x - slip
            if solid(sx, y):
                color, alpha = src[sx, y], 218 if y % 2 else 182
                if not solid(sx - 1, y):
                    color = lerp_color(color, CYAN[2], 0.65)
                elif not solid(sx + 1, y):
                    color = lerp_color(color, MAGENTA[2], 0.65)
            elif solid(sx + 1, y) or solid(sx + 2, y):
                color, alpha = CYAN[2], 200 if solid(sx + 1, y) else 80
            elif solid(sx - 1, y) or solid(sx - 2, y):
                color, alpha = MAGENTA[2], 200 if solid(sx - 1, y) else 80
            else:
                continue
            px[x, y] = (*color[:3], int(alpha * fade))
    return out


SPECTRE = ramp("#33529c #6189cf #9cc2f2 #d6eaff #ffffff")
REMANENT = {
    "ramps": {**dict.fromkeys("0afuA", SPECTRE), "p": ramp("#7ea6e4 #a9c8f4 #dcebff #ffffff #ffffff")},
    "inks": {"X": rgba("#1e3474"), "M": WHITE},
    "ink": rgba("#1e3474"),
    "chin": 16, "shoulder": 18, "hip": 31, "slim": True, "hem": 9, "elbows": (10, 10), "busy": "left",
    "eyes": ([""], [""]), "lids": ([""], [""]), "mouth": [""],
    "hair": ((REMANENT_HAT, 8, 1), (REMANENT_HAT_BACK, 8, 1), (REMANENT_HAT_SIDE, 8, 1)),
    "body": ((REMANENT_COAT, 9, 17), (REMANENT_COAT_BACK, 9, 17), (REMANENT_COAT_SIDE, 11, 17)),
    "behind": remanent_behind, "hold": remanent_hold, "finish": remanence,
}

# ---------------------------------------------------------------- Kael au combat

BATTLE_SIZE = (64, 56)
BATTLE_HEAD = grid_rows("""
......33............
......3443....33....
..33..34443..3322...
..34434444333332....
..344434444333322.22
.344434443333233222.
.3444344433332333221
34443444333323332211
34434333233323322211
343323r33r2333322111
.33s23sss23s33322111
.2sss2ssss2sss32211.
..ssssssssssssrq221.
..tssssssssssrrq11..
...ssssssssrrrq1....
....ssssssrrrq......
.....rrrrrqqq.......
""")
# Regard et bouche par humeur ; l'œil gauche, le plus proche, garde son éclat doré.
GAZE = {
    "calm": grid_rows("XX...XXX XW...XWX XY...XZX"),
    "keen": grid_rows("XX..XXXX XW...XWZ XY...XZX"),
    "ouch": grid_rows("X.....XX .X...X.. X.....XX"),
    "glad": grid_rows(".X....X. X.X..X.X"),
}
LIPS = {"calm": ["qq"], "keen": ["qqq"], "shout": ["MMM", "MMM"], "ouch": [".MM", "M.."], "glad": ["MWWM", ".MM."]}
BATTLE_TORSO = grid_rows("""
...ddddccccb..
.deeddcccccbb.
deedbdccccccbb
deedbdccccccbb
deedbdcccccbbb
88887877777766
dedcbcccccccbb
dedcbcccccccbb
dedcbccccccbbb
dddcbccccbbbbb
dccbbcbbbbbcbb
dccbbcccccccbb
.bbbbabbbbbbb.
""")
BATTLE_SCARF = grid_rows("""
.ghhhhhhhhg..
ghiihhhhhhhg.
hiihhgghhhhgf
ghhgghhhhhggf
.fgghhhhggff.
""")
BATTLE_SHOE = grid_rows("""
....110..
..22S210.
.3322S21.
443332221
111111110
""")
BATTLE_TOE = grid_rows("""
.....110.
...222110
..3322S10
.4332221.
33221....
""")
OPEN_PALM = grid_rows("3.3.3 33332 .332.")
PISTOL = grid_rows("""
..HIIIIIHH..
W9JJIIHHHHG.
87GHHHHGGGG.
..G99877GGG.
...GG..HGGG.
....GGG.GHH.
........HIHG
""")
PISTOL_UP = ["".join(column) for column in zip(*PISTOL)]
# Par direction du canon : dessin, place de la main sur la crosse, dessin de la main.
PISTOLS = {
    "left": (PISTOL, 8, 3, ["332", "321", ".21"]),
    "right": ([row[::-1] for row in PISTOL], 1, 3, ["233", "123", "12."]),
    "up": (PISTOL_UP, 3, 8, ["332", "321", "21."]),
    "down": ([row[::-1] for row in PISTOL_UP[::-1]], 1, 1, ["332", "321", ".21"]),
}
# Une pose par image. Articulations en pixels ; torse = (x, y, glissement des hanches) ;
# écharpe = (x, y, longueur, phase, pente) ; lumière = (x, y, rayon), posée après le contour.
POSES = (
    {"head": (21, 2), "mood": ("calm", "calm"), "torso": (25, 20, 0), "scarf": (38, 20, 23, 0.4, -0.05),
     "near": [(36, 23), (35, 30), (28, 30)], "gun": ("left", 14, 26),
     "legs": [[(35, 33), (39, 39), (41, 44)], [(31, 33), (27, 39), (27, 44)]]},
    {"head": (21, 3), "mood": ("calm", "calm"), "torso": (25, 21, 0), "scarf": (38, 21, 23, 1.5, -0.05),
     "near": [(36, 24), (35, 31), (28, 31)], "gun": ("left", 14, 27),
     "legs": [[(35, 33), (39, 39), (41, 44)], [(31, 33), (27, 39), (27, 44)]]},
    {"head": (12, 7), "mood": ("keen", "keen"), "torso": (19, 24, 5), "scarf": (30, 22, 28, 0.2, -0.12),
     "far": [(22, 27), (15, 31), (12, 27)], "near": [(31, 28), (39, 31), (45, 34)], "gun": ("right", 44, 31),
     "legs": [[(36, 36), (43, 39), (50, 43)], [(31, 36), (22, 38), (19, 44)]], "toe": True},
    {"head": (21, 5), "mood": ("keen", "keen"), "torso": (26, 23, 1), "scarf": (39, 22, 22, 2.6, -0.16),
     "far": [(29, 26), (25, 33), (20, 31)], "near": [(37, 26), (32, 33), (24, 29)], "gun": ("left", 10, 25),
     "legs": [[(37, 35), (44, 39), (45, 44)], [(32, 35), (25, 38), (24, 44)]], "light": (7.5, 27, 3.4)},
    # La bouche du canon tombe sur (6, 27) : l'écran de combat fait partir le laser de ce pixel.
    {"head": (15, 5), "mood": ("keen", "shout"), "torso": (20, 23, 4), "scarf": (32, 21, 29, 0.9, -0.2),
     "near": [(31, 26), (24, 28.4), (17, 29)], "gun": ("left", 6, 26),
     "legs": [[(36, 35), (43, 39), (49, 44)], [(31, 35), (22, 38), (22, 44)]], "light": (6.5, 27.5, 0)},
    {"head": (22, 3), "mood": ("keen", "calm"), "torso": (26, 21, 0), "scarf": (39, 20, 22, 3.4, -0.2),
     "palm": [(29, 24), (21, 28), (15, 22)], "near": [(38, 24), (43, 30), (43, 35)], "gun": ("down", 41, 34),
     "legs": [[(36, 34), (41, 39), (43, 44)], [(32, 34), (27, 39), (26, 44)]], "light": (14.5, 14, 4)},
    {"head": (28, 5), "mood": ("ouch", "ouch"), "torso": (31, 22, -5), "scarf": (44, 20, 17, 2.2, -0.3),
     "far": [(35, 25), (27, 29), (26, 20)], "near": [(42, 25), (46, 31), (43, 36)], "gun": ("left", 31, 35),
     "legs": [[(34, 34), (41, 38), (41, 44)], [(29, 34), (25, 39), (21, 44)]]},
    {"head": (20, 2), "mood": ("glad", "glad"), "torso": (24, 20, 0), "scarf": (36, 20, 22, 1.2, 0.2),
     "far": [(27, 23), (20, 28), (27, 31)], "near": [(36, 23), (44, 21), (45, 14)], "gun": ("up", 41, 2),
     "legs": [[(34, 33), (36, 39), (37, 44)], [(30, 33), (28, 39), (27, 44)]]},
)


def ribbon(p, x0, y0, length, phase, rise):
    """Pan d'écharpe au vent : une onde qui s'amplifie, plis éclairés selon leur pente, bout en queue d'aronde."""
    out = p.blank()
    for i in range(length):
        wave = phase + i * 0.36
        middle = y0 + rise * i + math.sin(wave) * 2.2 * min(1, i / 8)
        half = 2.8 * (1 - 0.3 * i / length)
        notch = max(0, i - length + 5) * 0.19
        for y in range(round(middle - half), round(middle + half) + 1):
            across = (y - middle) / half
            if abs(across) >= notch:
                tone = round(2.2 - across * 1.3 - math.cos(wave) * 0.8)
                put_px(out, x0 + i, y, p.pal["fghij"[max(0, min(4, tone))]])
    p.put(out)


def battle_leg(p, pts, shoe=BATTLE_SHOE, dim=0.0):
    """Hanche, genou, cheville, puis la basket posée au sol."""
    out = p.limb(pts, 6.4, 4.6, "A")
    out.alpha_composite(p.grid(shoe, round(pts[-1][0]) - 5, 44, "u"))
    p.put(out, dim=dim)


def battle_arm(p, pts, dim=0.0):
    """Bras dans la manche à bande réfléchissante."""
    p.put(p.limb(pts, 5.4, 4.2, "a", [2.8, "5"]), dim=dim, line=None if dim else "a")


def battle_head(p, pose):
    """Tête de trois quarts, avec le regard et la bouche de l'humeur."""
    (x, y), (gaze, lips) = pose["head"], pose["mood"]
    p.draw(BATTLE_HEAD, x, y)
    p.img.alpha_composite(p.grid(GAZE[gaze], x + 3, y + 10))
    p.img.alpha_composite(p.grid(LIPS[lips], x + 5, y + 15 - len(LIPS[lips])))


def battle_frame(pose) -> Image.Image:
    """Une image de combat, du plus lointain (écharpe, bras caché) au plus proche."""
    p = Puppet(KAEL_BATTLE, LEFT, 0, BATTLE_SIZE)
    ribbon(p, *pose["scarf"])
    if "far" in pose:
        x, y = pose["far"][-1]
        battle_arm(p, pose["far"], 0.35)
        p.draw(["332", "321"], round(x) - 2, round(y) - 1, "p", dim=0.25)
    if "palm" in pose:
        battle_arm(p, pose["palm"])
    battle_leg(p, pose["legs"][0], BATTLE_TOE if "toe" in pose else BATTLE_SHOE, 0.3)
    battle_leg(p, pose["legs"][1])
    x, y, lean = pose["torso"]
    p.put(p.grid(BATTLE_TORSO, x, y, lean=lean, start=2))
    battle_arm(p, pose["near"])
    aim, gx, gy = pose["gun"]
    pistol, dx, dy, hand = PISTOLS[aim]
    p.draw(pistol, gx, gy, line="X")
    p.draw(hand, gx + dx, gy + dy, "p", line="q")
    if "palm" in pose:
        px, py = pose["palm"][-1]
        p.draw(OPEN_PALM, px - 3, py - 2, "p")
    p.draw(BATTLE_SCARF, x - (lean > 3), y - 3)
    battle_head(p, pose)
    if "light" not in pose:
        return inked(p)
    x, y, radius = pose["light"]
    tint_near(p.img, x, y, 17, CYAN[4], 0.42)
    out = inked(p)
    for scale, color in ((1, CYAN[2]), (0.75, CYAN[3]), (0.5, WHITE)):
        fill_ellipse(out, x, y, radius * scale, radius * scale, color)
    glow_on_empty(out, x, y, radius + 5, radius + 5, CYAN[2], 190)
    return out


KAEL_BATTLE = {**KAEL, "ramps": {**KAEL["ramps"], "F": STEEL[1:]}}

# ---------------------------------------------------------------- Habitants : mêmes patrons, autres étoffes

def recolored(look, **ramps):
    """Rampes de `look`, certaines remplacées."""
    return {**look["ramps"], **{key.strip("_"): colors for key, colors in ramps.items()}}


# Agente d'entretien : foulard de wax noué, blouse lilas, gants de ménage.
FATOU_SCARF = grid_rows("""
.....12..23.....
....1342.2431...
.....1342431....
....223333221...
..224433373322..
.22443733333322.
.24333333733722.
.23337333333221.
.11111111111111.
.0............0.
.0............0.
""")
FATOU_SCARF_BACK = grid_rows("""
.....12..23.....
....1342.2431...
.....1342431....
....223333221...
..224433373322..
.22443733333322.
.24333333733722.
.23337333333221.
.22333373333211.
.22733333337211.
.12333733332211.
.11223333722111.
..111111111111..
....00000000....
.....rrrqq......
""")
FATOU_SCARF_SIDE = grid_rows("""
..........12.23.
.........1342431
..........13431.
....2233332221..
...244333733221.
..24433333333722
..23373333733221
..23333373333211
..11111111111111
.........1111111
..........11111.
...........000..
""")
FATOU = {
    **INFIRMIER,
    "ramps": recolored(INFIRMIER, _0=ramp("#5a1f24 #a8401c #e87a20 #ffa83c #ffd98c"), _5=GREEN, p=skin(SKIN_DARK),
                       a=ramp("#2c2458 #54459a #8a74d0 #b8a6ee #e8deff"), u=ramp("#2a1f38 #47385a #6d5a80 #9a87a8 #c8b8d0"),
                       A=ramp("#2a1f38 #47385a #6d5a80 #9a87a8 #c8b8d0"), F=ramp("#8a5a10 #d89a1c #ffd23c #ffec8c #fffbdc")),
    "inks": {"Y": rgba("#3a1f1a"), "R": rgba("#a8524e")},
    "glove": "F", "slim": True, "mouth": ["RR"],
    "hair": ((FATOU_SCARF, 8, 1), (FATOU_SCARF_BACK, 8, 1), (FATOU_SCARF_SIDE, 8, 1)),
}

# Mère de Luz : cheveux noirs, long manteau prune.
ANA = {
    **SAHAR,
    "ramps": recolored(SAHAR, _0=ramp("#120c1c #281a2e #452c42 #6b4558 #97687a"), _5=ramp("#3a1030 #6a1f48 #a03a62 #c86684 #f0a4b4"),
                       a=ramp("#2a0f2c #561d48 #862f60 #b4507c #dc86a4"), f=ramp("#6a5a5c #a8958c #dccdb8 #f6ecd8 #ffffff"),
                       p=skin(ramp("#94604a #c78e6c #e6b793"))),
    "inks": {**SAHAR["inks"], "T": rgba("#dc86a4")},
    "hair": INES["hair"], "rim": MAGENTA[2],
}

# Locataire des Néons : carré roux, manteau moutarde.
VOISINE = {
    **PASSANTE,
    "ramps": recolored(PASSANTE, _0=ramp("#3a1420 #6e2624 #a8432c #d86e3c #ffa868"), a=ramp("#4a2a14 #8a5a1a #c8902c #ecbc50 #ffe69a"),
                       k=ramp("#2a1f38 #47385a #6d5a80 #9a87a8 #c8b8d0"), p=skin(SKIN_MEDIUM)),
    "inks": {**PASSANTE["inks"], "X": rgba("#1a1226"), "Y": rgba("#4a7a5a")},
    "eyes": EVE["eyes"], "lids": INFIRMIER["lids"], "hair": EVE["hair"],
}
del VOISINE["hold"]

# Autre livreur VITE : même tenue que Tomas, poncho bleu et casque blanc.
LIVREUR = {
    **TOMAS,
    "ramps": recolored(TOMAS, a=ramp("#0e2f5e #155a9e #1f8fd8 #58c0f6 #b8ecff"), k=ramp("#57608a #8e98bd #c3cbe2 #e9eefb #ffffff"),
                       p=skin(SKIN_DARK), _0=ramp("#0c0a1a #1d1828 #372c3c #55465a #7a6a80")),
    "inks": {**TOMAS["inks"], "T": rgba("#6a4030")},
    "rim": CYAN[2],
}

# Habitant de la Ligne Zéro : bonnet rouge, barbe brune, vareuse kaki.
HABITANT = {
    **ORSO,
    "ramps": recolored(ORSO, _0=ramp("#1c1524 #35272f #594340 #846754 #b0917a"), a=ramp("#241f1a #433a28 #6b5f3a #958650 #c4b67c"),
                       k=ramp("#4a1420 #8a2230 #c83c40 #ec6c5c #ffac90"), f=ramp("#2a2440 #453e66 #6a6290 #948cb8 #c4bee0"),
                       A=ramp("#241f1a #433a28 #6b5f3a #958650 #c4b67c")),
    "rim": VIOLET[2],
}
del HABITANT["behind"], HABITANT["hold"], HABITANT["busy"]

CAST = {
    "orso": ORSO, "mira": MIRA, "sahar": SAHAR, "lou": LOU, "eve": EVE, "ines": INES, "aube": AUBE, "achour": ACHOUR,
    "tomas": TOMAS, "docker": DOCKER, "passante": PASSANTE, "passant": PASSANT,
    "gamin": GAMIN, "vigile": VIGILE, "infirmier": INFIRMIER, "pretre": PRETRE, "nocturne": NOCTURNE, "photon": PHOTON,
    "remanent": REMANENT,
    "fatou": FATOU, "ana": ANA, "voisine": VOISINE, "livreur": LIVREUR, "habitant": HABITANT,
}


def build_all(root: str) -> None:
    """Écrit les feuilles de Kael et de toute la distribution sous `root`/assets."""
    assets = os.path.join(root, "assets")
    build_sheet(KAEL, os.path.join(assets, "hero_overworld.png"))
    strip([battle_frame(pose) for pose in POSES], *BATTLE_SIZE).save(os.path.join(assets, "hero_battle.png"))
    for name, look in CAST.items():
        build_sheet(look, os.path.join(assets, "characters", f"npc_{name}.png"))


if __name__ == "__main__":
    build_all(os.path.dirname(HERE))
