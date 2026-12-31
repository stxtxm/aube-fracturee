"""Portraits de dialogue 64x64 (neutre, joyeux, inquiet) : trois quarts, clé haut-gauche, liseré néon à droite."""

import os

import numpy as np
from PIL import Image, ImageDraw

from art_common import (
    CONCRETE, CORAL, CYAN, GOLD, GREEN, INK, MAGENTA, NIGHT, ORANGE, RED, RUST, SKIN_DARK, SKIN_LIGHT, SKIN_MEDIUM,
    STEEL, VIOLET, WHITE,
    add_outline, glow_on_empty, lerp_color, ramp, rgba, strip,
)

PW = 64
NEUTRAL, HAPPY, WORRIED = 0, 1, 2
YY, XX = np.mgrid[0:PW, 0:PW] + 0.5


# ---------------------------------------------------------------- Formes (masques booléens 64x64)

def _courbe(pts, fermee=False, pas=24):
    """Courbe de Catmull-Rom passant par `pts` ; un point doublé fait un angle vif."""
    p = np.array(pts, float)
    p = np.vstack([p[-1:], p, p[:2]] if fermee else [p[:1], p, p[-1:]])
    u = np.linspace(0, 1, pas, endpoint=False)[:, None]
    arcs = [0.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u**2 + (3 * b - a - 3 * c + d) * u**3)
            for a, b, c, d in zip(p, p[1:], p[2:], p[3:])]
    return np.vstack(arcs if fermee else arcs + [p[-1:]])


def _forme(*pts, lisse=True):
    """Masque d'un contour fermé, suréchantillonné pour garder des bords propres."""
    im = Image.new("L", (PW * 8, PW * 8))
    ImageDraw.Draw(im).polygon([(x * 8, y * 8) for x, y in (_courbe(pts, True) if lisse else pts)], fill=255)
    return np.asarray(im.reduce(8)) > 127


def _ligne(*pts):
    """Masque d'une ligne brisée d'un pixel (fissures)."""
    im = Image.new("L", (PW, PW))
    ImageDraw.Draw(im).line([(int(x), int(y)) for x, y in pts], fill=255)
    return np.asarray(im) > 0


def _gonfle(m):
    """Masque élargi d'un pixel dans les quatre directions."""
    return m | _dec(m, 1, 0) | _dec(m, -1, 0) | _dec(m, 0, 1) | _dec(m, 0, -1)


def _ellipse(cx, cy, rx, ry):
    """Masque d'une ellipse pleine."""
    return ((XX - cx) / rx) ** 2 + ((YY - cy) / ry) ** 2 <= 1.0


def _dec(m, dx, dy):
    """Masque décalé de (dx, dy), sans repli d'un bord à l'autre."""
    out = np.zeros_like(m)
    out[max(0, dy):PW + min(0, dy), max(0, dx):PW + min(0, dx)] = m[max(0, -dy):PW - max(0, dy),
            max(0, -dx):PW - max(0, dx)]
    return out


def _meche(pts, larg, effile=1.8):
    """Trait effilé : masque, position t (racine 0, pointe 1) et u en travers (-1 côté lumière, +1 côté ombre)."""
    c = _courbe(pts)
    dx, dy = XX[..., None] - c[:, 0], YY[..., None] - c[:, 1]
    d = np.hypot(dx, dy)
    k = np.argmin(d, axis=2)
    t = k / (len(c) - 1)
    tx, ty = np.gradient(c, axis=0).T
    n = np.hypot(tx, ty) + 1e-9
    nx, ny = -ty / n, tx / n
    sens = np.where(nx * 0.6 + ny * 0.8 > 0, 1, -1)  # la normale qui fuit la lumière du haut-gauche
    w = np.maximum(larg * (1 - t**effile), 0.45)

    def pris(a):
        return np.take_along_axis(a, k[..., None], 2)[..., 0]

    u = (pris(dx) * nx[k] + pris(dy) * ny[k]) * sens[k] / w
    return pris(d) <= w, t, u


# ---------------------------------------------------------------- Toile indexée

class Toile:
    """Image matière + ton : une ombre descend d'un cran dans la rampe au lieu de salir la couleur."""

    def __init__(self):
        self.mat = np.zeros((PW, PW), int)
        self.ton = np.zeros((PW, PW), int)
        self.neon = np.zeros((PW, PW))
        self.rampes = [[(0, 0, 0, 0)]]

    def peint(self, masque, rampe, ton, portee=None, lisere=0.0):
        """Remplit `masque` ; `portee` = décalage de son ombre projetée, `lisere` = force du néon sur son bord droit."""
        if portee:
            self.ton[_dec(masque, *portee)] -= 1
        if rampe not in self.rampes:
            self.rampes.append(rampe)
        self.mat[masque] = self.rampes.index(rampe)
        self.ton[masque] = ton[masque] if isinstance(ton, np.ndarray) else ton
        self.neon[masque] = 0
        if lisere:
            self.borde(masque, lisere)

    def borde(self, masque, k, x0=38):
        """Reflet néon sur les deux derniers pixels de chaque ligne du masque ; `x0` épargne le dessous des cols."""
        reste = np.cumsum(masque[:, ::-1], axis=1)[:, ::-1] * masque
        self.neon[(reste == 2) & (XX > x0)] = k * 0.35
        self.neon[(reste == 1) & (XX > x0)] = k

    def lisse(self, rampe):
        """Efface les pixels isolés d'une matière : un aplat net se lit mieux qu'une texture."""
        ici = np.pad(self.mat == self.rampes.index(rampe), 1)
        ton = np.pad(self.ton, 1)
        for y, x in np.argwhere(ici):
            autour = [ton[y + dy, x + dx] for dx, dy in ((-1, 0), (0, -1), (1, 0), (0, 1)) if ici[y + dy, x + dx]]
            if autour and ton[y, x] not in autour:
                self.ton[y - 1, x - 1] = sorted(autour)[len(autour) // 2]

    def monte(self, masque, n, sur=None):
        """Éclaire (n > 0) ou assombrit (n < 0) sans changer de matière ; `sur` limite à une rampe."""
        if sur is not None:
            masque = masque & (self.mat == self.rampes.index(sur))
        self.ton[masque] += n

    def teint(self, masque, rampe, autre):
        """Change la couleur d'une matière (rougeur, barbe rase) en gardant son modelé et son néon."""
        self.rampes.append(autre)
        self.mat[masque & (self.mat == self.rampes.index(rampe))] = len(self.rampes) - 1

    def grille(self, x, y, rangs, pal):
        """Pose un tampon dessiné à la main : chaque lettre = (rampe, ton)."""
        for dy, rang in enumerate(rangs):
            for dx, ch in enumerate(rang):
                if ch in pal and 0 <= x + dx < PW and 0 <= y + dy < PW:
                    m = np.zeros((PW, PW), bool)
                    m[y + dy, x + dx] = True
                    self.peint(m, *pal[ch])

    def image(self, neon):
        """Couleurs finales : tons bornés à leur rampe, puis reflet néon additif."""
        im = Image.new("RGBA", (PW, PW), (0, 0, 0, 0))
        for y, x in np.argwhere(self.mat > 0):
            r = self.rampes[self.mat[y, x]]
            c = r[max(0, min(len(r) - 1, self.ton[y, x]))]
            k = self.neon[y, x]
            im.putpixel((int(x), int(y)),
                        tuple(min(255, int(c[i] * (1 - 0.6 * k) + neon[i] * k)) for i in range(3)) + (255,))
        return im


# ---------------------------------------------------------------- Matières

def _peau(r, teinte=None, k=0.0):
    """Rampe de peau partagée (3 tons) étendue à 6 : creux et ombres indigo, éclat ; `teinte` hâle ou rougit."""
    r = [lerp_color(c, teinte or c, k) for c in r]
    return [lerp_color(r[0], NIGHT[1], 0.6), lerp_color(r[0], NIGHT[2], 0.22), lerp_color(r[1], NIGHT[4], 0.18),
            lerp_color(r[1], r[2], 0.5), r[2], lerp_color(r[2], CHAUD, 0.5)]


CHAUD = rgba("#ffeed6")
BRUN = ramp("#1f1430 #3a2036 #5c3036 #854a3b #b06e48 #dca06a")
CUIVRE = ramp("#2c1030 #5a1c38 #94342f #cc5a35 #f08a45 #ffc583")
NEIGE = ramp("#3a4270 #6f7bab #a3b0d6 #d3dcf2 #f3f6ff #ffffff")
BLANC = ramp("#5b6296 #a3acd6 #e6ebfa #ffffff")
CORAIL = [lerp_color(CORAL[0], NIGHT[1], 0.6), CORAL[0], lerp_color(CORAL[0], CORAL[1], 0.55), CORAL[1], CORAL[2],
          lerp_color(CORAL[2], WHITE, 0.4)]
INDIGO = NIGHT[1:3] + [lerp_color(NIGHT[2], NIGHT[3], 0.5)] + NIGHT[3:] + [STEEL[3]]
SARCELLE = ramp("#0d2338 #114250 #17686f #26938f #55c4b2 #a8efdb")
FLUO = [lerp_color(ORANGE[0], NIGHT[1], 0.5)] + ORANGE + [lerp_color(ORANGE[3], WHITE, 0.5)]
NOIR = ramp("#0e0c20 #1c1a38 #302f59 #4d5088 #8089c0 #bcc8ec")
BLOND = ramp("#43284e #82566e #c4957d #efd391 #fff1c0 #ffffff")
JAUNE = ramp("#47283c #94592e #dd9d2c #ffcd40 #ffe988 #fffad6")
SAPIN = ramp("#0b1c2c #0d3639 #14574c #1f7d61 #4cb286 #a0e6c0")
ARGENT = ramp("#262b52 #4c5689 #828dba #b9c3e2 #e6ebfb #ffffff")
NACRE = ramp("#30335c #6469a0 #a0a6cc #d5d9ec #f4f4fc #ffffff")
PAILLE = ramp("#4e3560 #97766a #d8b97c #f5e09c #fff4c8 #ffffff")
AZUR = ramp("#1a2458 #28479a #3d79d4 #74aff2 #b4daff #e8f5ff")
BORDEAUX = ramp("#1d0f2c #431433 #722040 #a53a50 #d56c6e #f4a898")
CITRON = ramp("#23364a #4d7a3c #93b92f #d3f03c #f0ff96 #ffffff")
LAINE = CONCRETE + [STEEL[3]]
RASE = [lerp_color(CUIVRE[n + 1], SKIN_LIGHT[0], 0.45) for n in range(4)]
LEVRE = [lerp_color(RED[0], INK, 0.5), RED[0], lerp_color(RED[1], CORAL[1], 0.5)]


# ---------------------------------------------------------------- Traits du visage, dessinés à la main
# 0-5 tons de peau, a-d les mêmes (2-5) rougis ; k cil ; w blanc de l'œil, s blanc à l'ombre, h reflet, C larme ;
# p pupille, j i l iris du sombre au clair ; t dents, n nuit de la bouche, r langue ; u v V lèvres du sombre au clair ;
# g G H or. Chaque œil : [proche en x = 21, lointain en x = 36], rangs séparés par « | ».

YEUX = {
    "vif": [".22222..|..kkkkk.|.kkkkkkk|kksjjjsk|.kwjphwk|..wjiiw.|..wliiw.|...333..",
            "2222..|kkkkk.|kkkkkk|sjjjsk|wjphwk|wjiiw.|wliiw.|.333.."],
    "malin": ["........|..22222.|.kkkkkkk|kkkkkkkk|.kwjphwk|..wjiiw.|..wllww.|...333..",
              "......|22222.|kkkkkk|kkkkkk|wjphwk|wjiiw.|wllww.|.333.."],
    "plisse": ["........|........|..3333..|..kkkkk.|kkkjphkk|k.3333..|.222222.|..1111..",
               "......|......|.333..|kkkkk.|kjphkk|.333.k|22222.|.111.."],
    "rire": ["........|........|..kkkk..|.kkkkkk.|kk...kkk|k......k|...333..|........",
             "......|......|.kkkk.|kkkkkk|kk..kk|k....k|.333..|......"],
    "effroi": ["..kkkkk.|.kkkkkkk|kkwwwwsk|.kwwjjwk|.kwwphwk|..wwjiw.|..wwwww.|...333..",
               "kkkkk.|kkkkkk|wwwwsk|wwjjwk|wwphwk|wwjiw.|wwwww.|.333.."],
    "ride": ["..3333..|.2222222|..kkkkk.|.kkjjkk.|22wjphw.|..wjiiw.|2..222..|.2.333..",
             ".3333.|222222|kkkkk.|kjjkk.|wjphw2|wjiiw.|.222.2|.333.."],
    "ride_rire": ["........|..333...|..kkkk..|.kkkkkk.|kk....kk|2.3333.2|22.22...|...33...",
                  "......|.333..|.kkkk.|kkkkkk|kk..kk|.333.2|..22.2|.33..."],
    "ride_effroi": ["..2222..|.kkkkkk.|.kwwwskk|2wwjjww.|2wwphww.|..wjiw..|2.wwww..|.2.222..",
                    ".2222.|kkkkkk|kwwskk|wwjjw.|wwphw2|.wjiw.|.wwww2|.222.."],
    "las": ["........|........|..2222..|.3333333|kkkkkkkk|.kwjphwk|..wjiw..|.222222.|..1111..",
            "......|......|.222..|33333.|kkkkkk|wjphwk|.wjiw.|22222.|.111.."],
    "amande": ["........|..22222.|..kkkkk.|kkkkkkkk|.kwjphwk|..wjijw.|..3kkk..|...22...",
               "......|22222.|kkkkk.|kkkkkk|wjphwk|wjijw.|.kkk3.|.22..."],
    "serein": ["........|........|........|k......k|kk....kk|.kkkkkk.|...22...|........",
               "......|......|......|k....k|kk..kk|.kkkk.|..22..|......"],
    "amande_effroi": ["..22222.|..kkkkk.|kkkkkkkk|.kwwwwsk|.kwwjpwk|..wwjhw.|..3kkk..|...22...",
                      "22222.|kkkkk.|kkkkkk|wwwwsk|wwjpwk|wwjhw.|.kkk3.|.22..."],
    "ado": ["........|..22222.|.kkkkkkk|kkkkkkkk|k.jjphjk|..wjihw.|..wliiw.|..wwlw..|...333..",
            "......|22222.|kkkkkk|kkkkkk|jjphjk|wjihw.|wliiw.|.wlw..|.333.."],
    "ado_effroi": ["..kkkkk.|.kkkkkkk|k.wwwwwk|..wwwwww|..wwjpww|..wwihww|..wwwwww|...wwww.|...333..",
                   "kkkkk.|kkkkkk|wwwwwk|wwwwww|wwjpww|wwihww|wwwwww|.www..|.333.."],
    "dur": ["........|..11111.|.222222.|kkkkkkkk|.kwjphk.|..wjij..|...222..|........",
            "......|11111.|222222|kkkkkk|wjphk.|wjij..|.222..|......"],
    "dur_sourire": ["........|........|..1111..|k222222.|.kkkkkk.|..kjhk..|..2222..|........",
                    "......|......|.1111.|22222k|kkkkk.|kjhk..|2222..|......"],
    "dur_effroi": ["..1111..|.222222.|kkkkkkkk|.kwwwsk.|.kwjpwk.|..wjhw..|..wwww..|...222..",
                   ".1111.|222222|kkkkkk|wwwsk.|wjpwk.|wjhw..|wwww..|.222.."],
    "tendre": ["........|..22222.|k.kkkkkk|kkkjjjsk|.kwjphwk|..wjiiw.|..wllhw.|...333..",
               "......|22222.|kkkkkk|sjjjkk|wjphwk|wjiiw.|wllhw.|.333.."],
    "tendre_larme": ["........|..22222.|...kkkkk|.kkkjjsk|k.wjphwk|..wjiiw.|..hlhhC.|..Chh...",
                     "......|22222.|kkkk..|sjjkk.|wjphwk|wjiiw.|hlhhC.|.hhC.."],
    "fixe": ["..kkkkk.|.kkkkkkk|k.wwwwwk|..wjjjw.|.wjplpjw|.wjlhljw|..wjjjw.|..wwwww.|...333..",
             "kkkkk.|kkkkkk|wwwwwk|wjjjw.|jplpjw|jlhljw|wjjjw.|wwwww.|.333.."],
}

NEZ = {
    "droit": ["....3...", "....33..", "....43..", "....543.", "...4543.", "...45532", "...35552", "....2112",
              ".....33."],
    "rond": ["....33..", "....43..", "...443..", "..cddcb.", ".bcddccb", ".bccccbb", ".abccbba", "..a11a1.",
             "........"],
    "busque": ["....33..", "....43..", "....543.", "...4543.", "...45543", "...45532", "...35552", "....2122",
               ".....33."],
    "fin": ["....3...", "....43..", "....543.", "....543.", "....4543", "...45532", "...3112.", "........"],
    "mutin": ["........", "....3...", "....43..", "....543.", "....5543", "...45552", "...3112.", "........"],
}

BOUCHES = {
    "trait": ["......2.", "2111112.", "..333...", "...22..."],
    "rire": ["2......2", "1ttttt1.", "1nnnnn1.", ".1nrr1..", "..222..."],
    "stupeur": ["..111..", ".1ttt1.", ".1nnn1.", ".1nrr1.", "..222.."],
    "barbe": ["........", "........", "........", "..nnnn.."],
    "barbe_rire": ["........", "........", "ntttttn.", "nttttttn", "nnnnnnnn", ".nnrrrn.", "..nrrn.."],
    "barbe_oh": ["........", "........", "...nnn..", "..nnnnn.", "..nnrnn.", "...nnn.."],
    "narquois": ["......u2", "uuuuuu..", ".vvVv...", "..22...."],
    "sourire_large": ["u......u", "utttttu.", "utttttu.", ".uvvvu..", "..222..."],
    "douce": ["u......u", ".uuuuuu.", "..vVVv..", "...22..."],
    "close": ["2......2", "u......u", ".uuuuuu.", "..vVVv..", "...22..."],
    "tendre": ["u......u", ".u....u.", "..uuuu..", "..vVVv..", "...22..."],
    "eclat": ["u......u", "uttttttu", ".uttttu.", ".unrrnu.", "..uuuu..", "...22..."],
    "tremble": ["..uuuu..", ".uvvvvu.", "u......u", "...22..."],
    "parfaite": ["u........u", "uttttttttu", ".uttttttu.", "..uuuuuu..", "....22...."],
    "beate": ["u..........u", "uttttttttttu", ".uttttttttu.", "..uuttttuu..", "....uuuu....", ".....22....."],
    "hautaine": [".vvvvv.u", "uuuuuuu.", ".vVVVv..", "..222..."],
    "contractee": ["........", "uuuuuuuu", "utttttu.", "uuuuuuu.", "..222..."],
    "pincee": ["..uuuu..", ".uvvvvu.", "..uuuu..", "...22..."],
    "moue": [".......2", ".uuuuuu.", "..vVv...", "...22..."],
    "croc": ["u......u", "uttttttu", ".utttnu.", ".unrrnu.", "..uuuu..", "...22..."],
    "vague": [".u...u..", "u.uuu.u.", "......2.", "...22..."],
    "grimace": [".uuuuu..", "utttttu.", "u22222u.", "utttttu.", ".uuuuu..", "..222..."],
}

SOURCILS = {
    "calme": ([(21, 26), (25, 24.2), (29.5, 23.8)], [(36, 23.8), (39, 23.8), (42.5, 25.6)]),
    "leve": ([(21, 24.5), (25, 22.4), (29, 23.4)], [(36, 23.4), (39, 22.4), (42, 24.4)]),
    "inquiet": ([(21, 25), (25, 22.8), (29.5, 21)], [(35.5, 21), (39, 22.6), (42.5, 25)]),
    "severe": ([(20.5, 24), (25, 22.6), (29.5, 24.6)], [(36, 24.8), (39.5, 23), (43, 23.4)]),
    "fronce": ([(20.5, 22.6), (25, 23.4), (30, 26)], [(35.5, 26), (39, 23.4), (43, 23)]),
    "narquois": ([(21, 25.6), (25, 24), (29.5, 24.8)], [(36, 23), (39, 21.4), (42.5, 23)]),
}


def _rougi(peau, k=0.28):
    """Même peau, sang aux joues."""
    return [lerp_color(c, CORAL[1], k) for c in peau]


def _pal(peau, cil, iris, levres=LEVRE):
    """Couleurs des tampons d'un personnage ; `iris` et `levres` vont du sombre au clair."""
    pal = {str(n): (peau, n) for n in range(6)}
    pal |= {c: (_rougi(peau), n + 2) for n, c in enumerate("abcd")}
    pal |= {"k": (cil, 0), "s": (BLANC, 1), "w": (BLANC, 2), "h": (BLANC, 3), "t": (BLANC, 2)}
    pal |= {c: (iris, n) for n, c in enumerate("pjil")}
    pal |= {c: (levres, n) for n, c in enumerate("uvV")}
    pal |= {c: (GOLD, n + 2) for n, c in enumerate("gGH")}
    return pal | {"n": (LEVRE, 0), "r": (LEVRE, 2)}


def _traits(t, pal, yeux, nez, bouche, dy=0):
    """Yeux, nez, bouche : tampons nommés, posés à la même place sur tous les visages."""
    pres, loin = (oeil.split("|") for oeil in YEUX[yeux])
    t.grille(21, 26 + dy, pres, pal)
    t.grille(36, 26 + dy, loin, pal)
    t.grille(29, 29 + dy, NEZ[nez], pal)
    t.grille(34 - len(BOUCHES[bouche][0]) // 2, 39 + dy, BOUCHES[bouche], pal)


def _sourcils(t, nom, rampe, ton, larg=1.1, dy=0):
    """Sourcils nommés, peints après la frange pour rester lisibles."""
    for pts in SOURCILS[nom]:
        t.peint(_meche([(x, y + dy) for x, y in pts], larg, 6)[0], rampe, ton)


# ---------------------------------------------------------------- Éléments communs

def _chevelure(t, meches, rampe, anneau=(30, 26, 14, 15), portee=(1, 1), effile=1.8):
    """Peint les mèches de l'arrière vers l'avant ; `anneau` (cx, cy, rx, ry) situe le reflet du crâne."""
    cx, cy, rx, ry = anneau
    for pts, larg, ton in meches:
        m, pos, u = _meche(pts, larg, effile)
        tons = ton + (u < -0.3).astype(int) - (u > 0.4).astype(int)
        r = np.hypot((XX - cx) / rx, (YY - cy) / ry) + u * 0.07
        tons = tons + (np.abs(r - 1) < 0.1) * (u < 0.55) * (pos < 0.8)
        t.peint(m, rampe, tons, portee)


def _ombre_cheveux(t, meches, peau):
    """Ombre portée des mèches sur le front, posée avant les yeux pour ne pas les salir."""
    for pts, larg, _ in meches:
        t.monte(_dec(_meche(pts, larg)[0], 1, 2), -1, peau)


def _pli(t, pts, larg, rampe):
    """Pli de tissu : creux sombre, arête éclairée juste au-dessus."""
    m = _meche(pts, larg)[0]
    t.monte(_dec(m, -1, -1) & ~m, 1, rampe)
    t.monte(m, -1, rampe)


def _bande(t, pts, larg, rampe, ton, portee=(1, 1), lisere=0.0, effile=60):
    """Ruban de largeur constante (écharpe, sangle, galon), éclairé sur un bord et ombré sur l'autre."""
    m, _, u = _meche(pts, larg, effile)
    t.peint(m, rampe, ton + (u < -0.45).astype(int) - (u > 0.45).astype(int), portee, lisere)
    return m


def _tete(t, contour, peau, neon=0.75):
    """Visage de trois quarts : la joue lointaine et le dessous de la mâchoire passent à l'ombre."""
    face = _forme(*contour)
    t.peint(face, peau, 4, (1, 3), neon)
    t.monte(face & ~_dec(face, -3, 0), -1)
    t.monte(face & ~_dec(face, 3, -2), -1)
    return face


def _joues(t, peau, y=36, k=0.2):
    """Rougeur des deux pommettes."""
    t.teint(_ellipse(24.5, y, 3.4, 1.7) | _ellipse(42, y, 2.4, 1.7), peau, _rougi(peau, k))


def _bombe(t, m, cx, cy, rx, ry, rampe, bas=0, lisere=0.0):
    """Volume rond (casque, épaule blindée) : le ton suit la normale d'un ellipsoïde éclairé du haut-gauche."""
    x, y = (XX - cx) / rx, (YY - cy) / ry
    clair = -0.45 * x - 0.6 * y + 0.66 * np.sqrt(np.clip(1 - x * x - y * y, 0, 1))
    t.peint(m, rampe, bas + np.digitize(clair, [-0.1, 0.3, 0.62, 0.86]), (1, 2), lisere)


def _oreille(t, x, y, peau):
    """Oreille proche et son creux."""
    t.peint(_ellipse(x, y, 2.8, 4.2), peau, 4, (1, 1))
    t.peint(_ellipse(x + 0.3, y + 0.4, 1.3, 2.4), peau, 2)


def _buste(t, rampe, ton, contour=((29, 44), (40, 47), (50, 50.5), (57, 56), (60, 66), (60, 70), (2, 70), (2, 66),
                                   (5, 57), (11, 51), (20, 47))):
    """Épaules : flanc gauche éclairé, flanc droit dans l'ombre, liseré néon."""
    m = _forme(*contour)
    t.peint(m, rampe, ton, (0, -1), 0.8)
    t.monte(m & ~_dec(m, 4, 3) & (XX < 26), 1)
    t.monte(m & ~_dec(m, -7, 5) & (XX > 38), -1)
    return m


def _doigts(t, rampe, ton, doigts, larg=1.4):
    """Doigts d'une main, du plus lointain au plus proche, chacun détaché par un cerne sombre."""
    for pts in doigts:
        t.peint(_gonfle(_meche(pts, larg, 60)[0]) & (t.mat == t.rampes.index(rampe)), rampe, ton - 2)
        _bande(t, pts, larg, rampe, ton)


def _fele(t, trait, rampe, ardent=False):
    """Fissure d'or dans une matière : filet et son creux, ou cœur blanc à bord de braise quand elle s'embrase."""
    ici = t.mat == t.rampes.index(rampe)
    bord = _dec(trait, 1, 0) & ici  # d'un seul côté : cerné des deux, un trait en diagonale devient un damier
    if ardent:
        t.peint(bord, GOLD, 2)
    else:
        t.monte(bord, -2)
    t.peint(trait & ici, GOLD, 4 if ardent else 2)


def _eclaire(im, x, y, rayon, col, k):
    """Lumière d'une source en deux paliers (reste du pixel art) ; les matières sombres la renvoient peu."""
    loin = np.hypot(XX - x, YY - y) / rayon
    for py, px in np.argwhere(loin < 1):
        c = im.getpixel((int(px), int(py)))
        if c[3]:
            force = k * (1.0 if loin[py, px] < 0.6 else 0.5) * min(1.0, sum(c[:3]) / 480)
            im.putpixel((int(px), int(py)), lerp_color(c, col, force))


def _fini(t, neon, lueurs=(), halo=True):
    """Liseré sur la silhouette de la tête, couleurs, lueurs (x, y, rayon, couleur, force), contour encre."""
    t.borde((t.mat > 0) & (YY < 34), 0.8, 33)
    im = t.image(neon)
    for source in lueurs:
        _eclaire(im, *source)
    im = add_outline(im, INK)
    for x, y, rayon, col, _ in lueurs if halo else ():
        glow_on_empty(im, x, y, rayon, rayon, col, 90)
    return im


# ---------------------------------------------------------------- Personnages

NOISETTE = [BRUN[0], BRUN[2], BRUN[4], BRUN[5]]  # yeux de Kael et d'Inès, frère et sœur
VITE = ["ww....ww", "ww...ww.", ".ww..ww.", ".ww.ww..", "..wwww..", "..www...", "..ww...."]

# Fissure d'or dans l'œil gauche de Kael (le lointain) : dans l'iris, sous la paupière close, puis en plein œil.
FISSURE = [
    ["", "", "", "...G", "..Hj", ".jHG", ".i.G", "...g"],
    ["", "", "", "", "..GG", "...g"],
    ["", "", "...g", "..gG", "..GH", "..gG", "...G", "...g"],
]


def _kael(e):
    """Kael, 27 ans, livreur : écharpe corail de sa sœur, veste à galon réfléchissant, sac-cube VITE."""
    t = Toile()
    peau = _peau(SKIN_LIGHT)
    pal = _pal(peau, BRUN, NOISETTE)
    t.peint(_forme((1, 44), (3, 41), (17, 39), (22, 41), (22, 64), (1, 64), lisse=False), ORANGE, 1)
    t.peint(_forme((1, 44), (3, 41), (17, 39), (20, 42), lisse=False), ORANGE, 2)
    t.grille(2, 45, VITE, pal)
    _buste(t, INDIGO, 2)
    for pts in ([(3, 61), (12, 60), (24, 61)], [(36, 61), (47, 60), (59, 61)]):
        _bande(t, pts, 1.5, CYAN, 2, None)
    _bande(t, [(13, 49), (15, 56), (14, 66)], 2.0, ORANGE, 2)
    _bande(t, [(48, 49), (47, 56), (48, 66)], 2.0, ORANGE, 1)
    t.peint(_forme((19, 32), (36, 36), (38, 47), (21, 47)), peau, 0)
    _bande(t, [(19, 43), (30, 46), (42, 43)], 3.0, CORAIL, 1, None)
    _bande(t, [(24, 53), (21, 59), (23, 67)], 4.0, CORAIL, 3)
    _bande(t, [(16.5, 47.5), (23, 53), (33, 54), (41, 51), (45, 46)], 2.9, CORAIL, 3, (1, 1), 0.9)
    _bande(t, [(17, 43), (23, 48), (32, 49.5), (40, 47), (44, 42)], 2.7, CORAIL, 3, (1, 1), 0.9)
    _chevelure(t, [
        ([(20, 24), (14, 31), (13, 40)], 3.6, 1),
        ([(23, 28), (19, 36), (20, 43)], 3.0, 1),
        ([(18, 20), (11, 26), (8, 34)], 4.0, 2),
        ([(19, 16), (10, 19), (5, 26)], 4.2, 2),
        ([(21, 12), (12, 12), (6, 17)], 4.2, 3),
    ], BRUN)
    _tete(t, [(30, 9), (40, 12), (45, 20), (44.4, 27), (45.4, 32), (43.4, 38), (39.5, 44), (35, 46.8), (30, 45.5),
              (24, 41), (19.5, 35), (17, 27), (18, 16)], peau)
    _oreille(t, 18.5, 32, peau)
    frange = [
        ([(20, 16), (17, 22), (18, 30)], 2.4, 2),
        ([(25, 11), (20, 17), (19, 22), (22, 28)], 3.0, 3),
        ([(27, 10), (24, 16), (25, 20), (29, 24)], 3.2, 3),
        ([(30, 10), (30, 15), (32, 19), (36, 22)], 3.2, 3),
        ([(33, 10), (37, 14), (39, 18), (43, 21)], 3.0, 3),
        ([(36, 11), (43, 15), (46, 20), (46, 26)], 2.6, 2),
    ]
    _ombre_cheveux(t, frange, peau)
    _traits(t, pal, ("vif", "rire", "effroi")[e], "droit", ("trait", "rire", "stupeur")[e])
    t.grille(36, 26, FISSURE[e], pal)
    if e == WORRIED:
        _fele(t, _ligne((39, 33), (38, 35), (40, 38), (39, 41)) | _ligne((40, 38), (42, 40)), peau)
    t.peint(_ellipse(30, 20, 15.5, 13.5) & (YY < 17), BRUN, 2)
    _chevelure(t, [
        ([(24, 11), (17, 6), (10, 7)], 3.8, 3),
        ([(39, 14), (46, 12), (50, 15)], 3.2, 2),
        ([(36, 11), (42, 6), (47, 5)], 3.6, 2),
        ([(33, 10), (36, 5), (35, 1)], 3.6, 3),
        ([(27, 10), (22, 4), (16, 2)], 3.8, 3),
        ([(30, 10), (29, 5), (25, 1)], 3.4, 3),
    ] + frange, BRUN)
    t.lisse(BRUN)
    _sourcils(t, ("calme", "leve", "inquiet")[e], BRUN, 0)
    return _fini(t, CYAN[2])


LANTERNE = ["...2..2...", "...3..3...", ".34555543.", ".23444432.", "..cWWWWc..", "..CWWWWC..", "..WWWWWW..",
            "..WWWWWW..",
            "..CWWWWC..", "..cWWWWc..", ".34555543.", ".23333321.", "..122211.."]


def _bonnet(t):
    """Bonnet de docker : dôme côtelé, revers à larges côtes."""
    dome = _forme((29, 2), (38, 4), (44.5, 10), (47, 19), (30, 22), (13.5, 19), (14.5, 11), (20, 4.5))
    t.peint(dome, LAINE, 3, (1, 2))
    for x in (17, 22, 27, 33, 39, 44):
        t.monte(_meche([(29, 0), ((29 + x) / 2 + (x - 29) * 0.3, 7), (x, 18)], 0.8, 40)[0] & dome, -1)
    t.monte(dome & _ellipse(23, 9, 6, 4), 1)
    revers = _forme((12, 16), (21, 18), (30, 18.4), (40, 18), (48, 16), (48.5, 21), (40, 23.6), (30, 24), (20, 23.6),
                    (11.5, 21))
    t.peint(revers, LAINE, 4, (0, 2))
    for ombre in (np.floor(XX) % 3 == 0, ~_dec(revers, 0, -1), XX > 40):
        t.monte(revers & ombre, -1)


def _orso(e):
    """Orso, 68 ans, docker-électricien : bonnet, barbe blanche, gilet orange sur caban, lanterne LED."""
    t = Toile()
    peau = _peau(SKIN_LIGHT, CORAL[1], 0.12)
    pal = _pal(peau, INDIGO, [STEEL[0], STEEL[1], STEEL[3], STEEL[4]])
    _buste(t, INDIGO, 2, ((29, 43), (41, 46), (52, 49.5), (60, 55), (63, 66), (63, 70), (-1, 70), (-1, 66), (3, 56),
                          (9, 50), (18, 46)))
    gilet = _forme((8, 52), (20, 47), (30, 66), (42, 47), (54, 51), (57, 70), (5, 70), lisse=False)
    t.peint(gilet, FLUO, 3, (0, 1))
    t.monte(gilet & (XX > 47), -1)
    for pts in ([(16, 53), (18, 58), (19, 68)], [(47, 53), (45, 58), (44, 68)]):
        _bande(t, pts, 2.4, STEEL, 4)
    # col relevé du caban
    t.peint(_forme((12, 52), (17, 41), (24, 46), (28, 58), (22, 56), lisse=False), INDIGO, 3, (1, 1))
    t.peint(_forme((49, 51), (46, 41), (39, 47), (34, 58), (41, 56), lisse=False), INDIGO, 2, (1, 1), 0.8)
    _tete(t, [(30, 9), (41, 12), (46, 20), (45.4, 27), (46.6, 33), (45, 39), (41, 45), (35, 47.5), (28, 46), (22, 42),
              (18, 35), (16, 27), (17, 16)], peau)
    _joues(t, peau)
    _oreille(t, 17.5, 32, peau)
    _chevelure(t, [
        ([(44, 34), (45, 41), (44, 49)], 3.2, 2),
        ([(18.5, 27), (17.5, 36), (21, 45)], 2.6, 3),
        ([(40, 42), (42, 48), (42, 54)], 3.4, 2),
        ([(20, 36), (20, 43), (25, 51)], 3.2, 3),
        ([(36, 43), (38, 50), (39, 57)], 3.6, 2),
        ([(23, 40), (24, 47), (29, 55)], 3.4, 3),
        ([(28, 42), (29, 50), (32, 58)], 3.4, 3),
        ([(33, 43), (34, 51), (36, 60)], 3.4, 3),
    ], NEIGE, (0, 0, 1, 1), (1, 2))
    t.lisse(NEIGE)
    _traits(t, pal, ("ride", "ride_rire", "ride_effroi")[e], "rond", ("barbe", "barbe_rire", "barbe_oh")[e])
    _chevelure(t, [([(37, 38), (43, 38), (48, 42.5)], 2.3, 3), ([(36, 38), (30, 38), (24, 43)], 2.6, 3)], NEIGE,
               (0, 0, 1, 1), (0, 1))
    _bonnet(t)
    _sourcils(t, ("calme", "leve", "inquiet")[e], NEIGE, 4, 1.7, 1)
    if e != WORRIED:
        return _fini(t, CYAN[2])
    # lanterne pendue au poing levé
    _bande(t, [(6, 40), (3.6, 50), (3, 68)], 3.8, INDIGO, 3, (1, 1))
    t.peint(_ellipse(8, 38, 5, 2.6), peau, 3, (1, 1))
    _doigts(t, peau, 4, [[(12, 36.4), (11.6, 39)], [(9.6, 35.2), (9.2, 39.4)], [(6.9, 34.8), (6.6, 39.4)],
                         [(4.2, 35.4), (4.2, 39)]], 1.45)
    fer = {**{str(n): (STEEL, n) for n in range(6)}, "c": (CYAN, 2), "C": (CYAN, 3), "W": (CYAN, 4)}
    avant = t.mat.copy(), t.ton.copy()
    t.grille(4, 41, LANTERNE, fer)
    t.monte(_gonfle((t.mat != avant[0]) | (t.ton != avant[1])) & (t.mat == avant[0]) & (t.ton == avant[1]), -3)
    return _fini(t, CYAN[2], [(9, 48, 13, CYAN[3], 0.55)])


def _verre(t, cx, cy, r, rampe):
    """Verre de lunettes cerclé d'acier : reflet en croissant et éclat diagonal."""
    rond = _ellipse(cx, cy, r, r)
    t.peint(rond, STEEL, 2, (1, 1))
    t.monte(rond & ~_dec(rond, 1, 1), 2)
    t.monte(rond & ~_dec(rond, -1, -1), -1)
    verre = _ellipse(cx, cy, r - 1.6, r - 1.6)
    t.peint(verre, rampe, 1)
    t.monte(verre & ~_dec(verre, -1, -1), 1)
    t.monte(verre & (np.abs((XX - cx) + (YY - cy) + 1.5) < 1.1), 2)


def _main_v(t):
    """Main mécanique de Mira, deux doigts en V."""
    _bande(t, [(55.6, 66), (55.6, 54)], 3.0, STEEL, 2)
    _bande(t, [(52.4, 53.4), (59, 53.4)], 0.8, CYAN, 2, (0, 1))
    _doigts(t, STEEL, 3, [[(53.6, 46), (52.4, 35.4)], [(57.6, 46), (60.8, 35.6)]], 1.6)
    _bombe(t, _ellipse(55.6, 48.2, 4.7, 4.2), 55, 48, 7, 7, STEEL, 1)
    _doigts(t, STEEL, 4, [[(59.4, 46.6), (59.2, 49)], [(56.8, 46.6), (56.6, 49.4)], [(52.2, 50.6), (54.4, 49.6),
            (57.6, 50)]], 1.2)
    for x, y in ((51, 41), (58, 41)):
        t.grille(x, y, ["ccc"], {"c": (CYAN, 2)})


def _mira(e):
    """Mira, 34 ans, ingénieure : cuivre rasé d'un côté, lunettes de soudeur, bomber sarcelle, bras mécanique."""
    t = Toile()
    peau = _peau(SKIN_LIGHT)
    pal = _pal(peau, CUIVRE, [INDIGO[0], SARCELLE[2], SARCELLE[3], SARCELLE[4]], [peau[0],
            lerp_color(RED[1], peau[1], 0.4), lerp_color(RED[2], peau[3], 0.4)])
    t.peint(_forme((38, 8), (47, 12), (51, 21), (51, 31), (47.6, 38), (44, 38), (42, 24)), CUIVRE, 0)
    _chevelure(t, [([(40, 10), (48, 20), (46.6, 38)], 2.6, 1), ([(41, 9), (51, 18), (49.6, 37)], 2.6, 2)], CUIVRE,
               (30, 26, 22, 18), effile=3)
    _buste(t, SARCELLE, 2)
    _pli(t, [(11, 52), (15, 57), (16, 68)], 0.7, SARCELLE)
    _pli(t, [(18, 57), (22, 61), (24, 68)], 0.7, SARCELLE)
    # bras mécanique : épaule blindée, joint lumineux
    bras = _forme((45.6, 54), (51, 49.4), (57.6, 51.6), (62, 59), (63, 70), (47, 70), (45, 61))
    _bombe(t, bras, 53, 58, 11, 11, STEEL, 0)
    t.borde(bras, 0.8)
    _bande(t, [(46.4, 60.2), (54, 58.8), (64, 61.4)], 0.9, CYAN, 2, (0, 1))
    t.monte(_meche([(47, 57), (50, 53), (55, 51.6)], 0.6, 30)[0] & bras, -2)
    t.peint(_forme((22, 38), (38, 40), (39, 50), (31, 60), (22, 51)), peau, 2)
    t.peint(_forme((23, 53), (30, 57), (38, 52), (36, 62), (31, 68), (25, 62)), INDIGO, 1)
    # col côtelé du bomber
    for pts, ton in (([(20.5, 44), (23, 53), (30, 63)], 3), ([(41, 46), (38, 54), (31, 63)], 2)):
        t.monte(_bande(t, pts, 2.6, SARCELLE, ton, (1, 1), 0.5) & (np.floor(YY) % 2 == 0), -1)
    _tete(t, [(30, 9), (40, 12), (44.6, 20), (44, 27), (44.8, 32), (42.6, 38), (38.5, 43.5), (34.5, 46), (30, 44.5),
              (24, 40), (19.5, 34), (17, 27), (18, 16)], peau)
    _joues(t, peau)
    rase = _forme((14.5, 20), (17, 11), (26, 7), (26, 18), (22, 23), (20.5, 30), (16, 30))
    t.peint(rase, RASE, 2)
    t.monte(rase & _dec(rase, -2, -3), 1)
    _oreille(t, 18.5, 33, peau)
    t.grille(16, 36, ["c", "C"], {"c": (CYAN, 2), "C": (CYAN, 4)})
    frange = [([(28, 15), (39, 15), (45, 27)], 3.0, 3), ([(25, 15), (36, 13), (42.6, 23)], 3.0, 3)]
    _ombre_cheveux(t, frange, peau)
    t.grille(23, 34, ["b..b", ".b"], pal)
    t.grille(39, 35, ["b.b"], pal)
    _traits(t, pal, ("malin", "vif", "effroi")[e], "mutin", ("narquois", "sourire_large", "grimace")[e])
    _chevelure(t, [
        ([(34, 12), (47, 12), (50.6, 27)], 3.6, 2),
        ([(19, 15), (24, 4), (37, 3)], 3.8, 3),
        ([(22, 12), (33, 4), (46, 10)], 4.2, 3),
        ([(24, 14), (36, 8), (50, 18)], 4.2, 3),
    ] + frange, CUIVRE)
    t.lisse(CUIVRE)
    # lunettes relevées
    _bande(t, [(14.5, 19), (18, 14), (31, 12), (45, 13)], 1.3, RUST, 1)
    _verre(t, 25, 12.5, 5.2, CYAN)
    _verre(t, 38, 11.5, 5.0, CYAN)
    _sourcils(t, ("narquois", "leve", "inquiet")[e], CUIVRE, 1)
    if e == HAPPY:
        _main_v(t)
    return _fini(t, MAGENTA[2])


PAVILLON = ["..444..", ".41113.", "4155312", "4154312", "3143312", ".31112.", "..222.."]


def _sahar(e):
    """Sahar, 41 ans, médecin de rue : cheveux noirs tirés, mèche blanche, blouse ouverte sur tunique verte."""
    t = Toile()
    peau = _peau([lerp_color(a, c, 0.5) for a, c in zip(SKIN_DARK, SKIN_MEDIUM)])
    pal = _pal(peau, NOIR, [NOIR[0], SKIN_DARK[0], SKIN_DARK[1], SKIN_MEDIUM[1]], [peau[0],
            lerp_color(RED[0], peau[2], 0.35), lerp_color(RED[1], peau[4], 0.55)])
    # chignon bas, masse sombre derrière la joue
    t.peint(_ellipse(11.5, 27, 6.5, 6.5), NOIR, 2)
    _chevelure(t, [([(15, 21), (6, 23), (7, 32)], 2.4, 2), ([(7, 30), (12, 35), (17, 29)], 2.2, 1),
                   ([(14, 24), (9, 27), (13, 30)], 1.8, 3)], NOIR, (0, 0, 1, 1))
    t.peint(_forme((38, 8), (45, 13), (47, 22), (46.8, 30), (44.6, 34), (42, 26)), NOIR, 1)
    _buste(t, NEIGE, 2)
    t.peint(_forme((22, 38), (38, 40), (39.4, 50), (31, 58), (21.6, 50)), peau, 2)
    t.peint(_forme((20, 48), (30.6, 54.6), (41, 48), (42, 70), (18, 70), lisse=False), SAPIN, 2)
    _bande(t, [(21, 47), (30.6, 54), (40, 47.4)], 1.7, SAPIN, 3)
    t.monte(_forme((30, 56), (32, 56), (32, 70), (30, 70), lisse=False), -1)
    # revers de blouse
    t.peint(_forme((21, 44), (24.6, 54), (27.6, 70), (19, 70), (14.6, 58), (17.6, 55.6), (12, 51.4), lisse=False),
            NEIGE, 4, (1, 1))
    t.peint(_forme((40, 45), (37.6, 54), (34.6, 70), (43, 70), (47, 58), (44, 55.6), (49.6, 51.4), lisse=False), NEIGE,
            3, (1, 1))
    # stéthoscope, croix LED
    _bande(t, [(20.6, 45), (22.4, 55), (25, 66)], 1.1, NOIR, 2)
    _bande(t, [(40.4, 46), (39.6, 52), (40.6, 58)], 1.1, NOIR, 2)
    t.grille(37, 56, PAVILLON, {str(n): (STEEL, n) for n in range(6)})
    t.grille(51, 57, [".g.", "ggg", ".g."], {"g": (GREEN, 2)})
    _tete(t, [(30, 10), (39.5, 12.5), (44.4, 20), (43.8, 27), (44.8, 31.5), (42.6, 38), (38.5, 44), (34.5, 47),
              (30, 45.5), (24.5, 41), (20, 34), (17.5, 27), (18.5, 17)], peau)
    _joues(t, peau, 36, 0.12)
    _oreille(t, 18.5, 32.5, peau)
    t.grille(17, 37, ["w", "s"], pal)
    calotte = _forme((15.5, 31), (13.5, 19), (19, 8), (30, 4), (40, 7), (46, 15), (46.4, 25), (43, 19), (37, 14.6),
                     (29, 15), (22.5, 20), (19.6, 29))
    t.monte(_dec(calotte, 1, 2), -1, peau)
    _traits(t, pal, ("amande", "serein", "amande_effroi")[e], "busque", ("douce", "close", "pincee")[e])
    t.peint(calotte, NOIR, 2)
    _chevelure(t, [
        ([(46, 22), (40, 9), (24, 7)], 1.8, 2),
        ([(43, 18), (33, 8), (17, 16)], 2.2, 2),
        ([(38, 14.5), (27, 9), (14, 22)], 2.2, 3),
        ([(24, 18), (19, 21), (16, 28)], 2.2, 2),
    ], NOIR, (29, 25, 14, 15), (0, 1))
    _chevelure(t, [([(34, 14.4), (25, 10.6), (17, 19.6)], 1.9, 3)], NEIGE, (0, 0, 1, 1), (0, 1), 5)
    _chevelure(t, [([(20.5, 22), (19.5, 30), (22, 38)], 0.8, 2)], NOIR, (0, 0, 1, 1))
    t.lisse(NOIR)
    _sourcils(t, ("calme", "leve", "inquiet")[e], NOIR, 1)
    if e == WORRIED:
        # main au menton, index le long de la joue
        _bande(t, [(27, 58), (22, 68)], 5.0, NEIGE, 4, (1, 1))
        main = _forme((22.4, 43), (26.6, 45.6), (33.8, 48.6), (33.6, 53.6), (28.4, 56.2), (23.2, 53.6), (21.6, 48))
        t.peint(_gonfle(main), peau, 0)
        t.peint(main, peau, 4)
        _doigts(t, peau, 4, [[(26, 50), (24.4, 44), (25, 38.6)], [(33, 50.4), (37, 47.8), (39.4, 45)],
                             [(33.4, 53.6), (29, 52.8)], [(33, 51), (28.6, 50)]])
    return _fini(t, CYAN[2])


OREILLE_LED = ["3.........", "332.......", "3l322.....", "3ll3322...", "32lll3322.", ".3llll3322", ".3lllll332",
               ".322llll22", ".332222222", "..33222222"]


def _lou(e):
    """Lou, 16 ans, hackeuse : cheveux décolorés, casque à oreilles LED, grand sweat jaune."""
    t = Toile()
    peau = _peau(SKIN_LIGHT, WHITE, 0.12)
    pal = _pal(peau, BRUN, VIOLET[:4], [peau[0], lerp_color(RED[1], peau[2], 0.6), lerp_color(RED[2], peau[4], 0.5)])
    led = (CYAN, MAGENTA, RED)[e]
    _chevelure(t, [
        ([(22, 24), (15, 34), (10, 42)], 4.0, 1),
        ([(24, 30), (19, 38), (17, 46)], 3.6, 1),
        ([(41, 24), (48, 34), (51, 42)], 3.6, 1),
        ([(40, 30), (45, 38), (45, 46)], 3.2, 1),
    ], BLOND)
    # capuche en boule derrière la nuque, puis sweat
    t.peint(_forme((14, 50), (15, 42), (24, 40), (36, 40), (47, 42), (50, 50), (40, 56), (22, 56)), JAUNE, 2, None, 0.8)
    t.peint(_forme((24, 40), (37, 42), (37, 50), (31, 54), (24, 50)), peau, 2)
    _buste(t, JAUNE, 3, ((22, 50), (30, 55), (40, 50), (52, 51), (59, 56), (62, 66), (62, 70), (0, 70), (0, 66),
                         (3, 57), (10, 51)))
    _pli(t, [(13, 54), (17, 60), (17, 68)], 0.8, JAUNE)
    _pli(t, [(51, 53), (47, 59), (46, 68)], 0.8, JAUNE)
    _bande(t, [(16, 45), (22, 53), (31, 57), (40, 53), (47, 45)], 2.6, JAUNE, 3, (1, 2), 0.8)
    _bande(t, [(25, 57), (24, 61), (25, 66)], 0.9, NEIGE, 4)
    _bande(t, [(37, 57), (38, 61), (37, 66)], 0.9, NEIGE, 3)
    _tete(t, [(30, 12), (40, 14), (45, 22), (44.6, 29), (45.4, 34), (42.8, 40), (38, 45), (34.5, 47), (30, 45.5),
              (24, 41.5), (19.5, 36), (17, 29), (18, 19)], peau)
    _joues(t, peau, 38, 0.26)
    frange = [
        ([(21, 16), (17, 24), (18, 34)], 2.6, 3),
        ([(25, 13), (20, 19), (21, 28)], 3.0, 3),
        ([(28, 12), (25, 18), (27, 25)], 3.0, 3),
        ([(31, 12), (32, 18), (35, 24)], 3.2, 3),
        ([(35, 12), (39, 18), (41, 24)], 3.0, 3),
        ([(38, 13), (45, 20), (46, 33)], 2.8, 2),
    ]
    _ombre_cheveux(t, frange, peau)
    _traits(t, pal, ("ado", "rire", "ado_effroi")[e], "mutin", ("moue", "croc", "vague")[e], 2)
    t.peint(_ellipse(30, 21, 15.6, 13) & (YY < 18), BLOND, 3)
    _chevelure(t, [([(34, 10), (45, 11), (49, 22)], 3.8, 2)] + frange, BLOND, (30, 29, 14, 15))
    for pts in ([(30, 5), (24, 9), (22, 15)], [(30, 5), (30, 10), (31, 16)], [(30, 5), (37, 9), (40, 15)]):
        t.monte(_meche(pts, 2.4)[0], -2, BLOND)  # racines sombres
    t.lisse(BLOND)
    # casque : arceau, oreilles, écouteur
    _bande(t, [(14.5, 30), (15, 15), (22, 7.5), (31, 5.5), (40, 7.5), (47, 16), (47.5, 28)], 1.7, INDIGO, 2)
    metal = {"2": (INDIGO, 2), "3": (INDIGO, 3), "l": (led, 2)}
    t.grille(15, 1, OREILLE_LED, metal)
    t.grille(37, 1, [rang[::-1] for rang in OREILLE_LED], metal)
    _bombe(t, _ellipse(15.5, 32.5, 5.6, 7.6), 15.5, 32.5, 8, 10, INDIGO, 0)
    t.peint(_ellipse(15.5, 32.5, 3.6, 5.6), led, 2)
    t.peint(_ellipse(15.5, 32.5, 2.4, 4.4), INDIGO, 1)
    _sourcils(t, ("calme", "leve", "inquiet")[e], BRUN, 3, 0.9, 1)
    return _fini(t, MAGENTA[2])


def _eve(e):
    """Ève, 52 ans, PDG de HELIA : carré argenté, tailleur blanc asymétrique, boucle soleil, lumière dorée froide."""
    t = Toile()
    peau = _peau(SKIN_LIGHT, NEIGE[4], 0.22)
    pal = _pal(peau, NOIR, [NOIR[0], GOLD[0], GOLD[1], GOLD[3]], [peau[0], lerp_color(MAGENTA[0], RED[1], 0.6),
            lerp_color(RED[1], RED[2], 0.4)])
    # carré : masse nette, coupée au ras de la mâchoire
    t.peint(_forme((31, 3), (20, 4.6), (12.4, 12), (10.8, 25), (10.8, 38), (11.5, 45), (22, 46.5), (44, 44), (50.5, 42),
                   (51.2, 30), (50.2, 15), (43, 6)), ARGENT, 1)
    _chevelure(t, [
        ([(38, 7), (46, 16), (48, 30), (46, 45)], 2.6, 1),
        ([(38, 5), (48, 13), (49.6, 28), (48.6, 44)], 2.2, 2),
        ([(30, 6), (19, 14), (17, 28), (20, 49)], 2.6, 2),
        ([(30, 5), (17, 12), (14, 27), (16, 48)], 2.0, 2),
        ([(29, 4), (14.6, 11), (11.8, 27), (12.6, 46)], 2.0, 3),
    ], ARGENT, (30, 26, 18, 18), (1, 1), 30)
    _buste(t, NACRE, 3, ((30, 48), (41, 48), (52, 48.5), (61, 53), (63, 66), (63, 70), (-1, 70), (-1, 66), (1, 54),
                         (9, 49), (20, 48)))
    t.peint(_forme((23, 38), (38, 40), (39, 50), (33, 57), (23, 51)), peau, 2)
    # col montant d'un seul côté, fermeture en diagonale gansée d'or
    pan = _forme((22, 48), (30, 56), (24, 70), (-2, 70), (2, 56), (12, 50), lisse=False)
    t.peint(pan, NACRE, 4, (1, 1))
    t.monte(pan & _forme((30, 54), (24, 57), (14, 62), (10, 70), (30, 70)), -1)
    _pli(t, [(9, 52), (14, 57), (22, 60)], 0.8, NACRE)
    _pli(t, [(3, 58), (6, 63), (6, 70)], 0.8, NACRE)
    t.peint(_forme((48, 37), (50, 49), (38, 62), (24, 70), (30, 57), (40, 47), lisse=False), NACRE, 3, (-1, 1), 0.9)
    _bande(t, [(47.5, 38), (41, 47.5), (31, 57), (23, 67)], 0.9, GOLD, 3)
    _tete(t, [(30, 9.5), (40, 12), (44.6, 20), (43.8, 27), (45.2, 31.5), (42, 38), (38.6, 43.5), (35.4, 46.6),
              (31.5, 45.8), (25, 41.5), (20.4, 35.5), (17.5, 27), (18, 16)], peau)
    t.monte(_forme((19, 34), (25, 36.5), (29, 41), (32, 45), (24, 42)), -1, peau)
    _oreille(t, 18.5, 32, peau)
    frange = [
        ([(36, 6), (24, 10), (18, 19), (18, 29)], 3.4, 3),
        ([(37, 6), (28, 12), (23, 18), (21, 25)], 3.2, 3),
        ([(37, 7), (33, 13), (28, 18), (24, 21)], 2.8, 3),
        ([(37, 6), (44, 10), (47, 19), (46.5, 34)], 3.2, 2),
        ([(37, 7), (41, 13), (44, 18), (45, 25)], 2.8, 3),
    ]
    _ombre_cheveux(t, frange, peau)
    t.grille(28, 37, ["..3", ".3", "3"], pal)
    _traits(t, pal, ("dur", "dur_sourire", "dur_effroi")[e], "fin", ("hautaine", "parfaite", "contractee")[e])
    _chevelure(t, [([(32, 5), (24, 5), (17, 10)], 3.0, 3)] + frange, ARGENT)
    t.lisse(ARGENT)
    t.peint(_ellipse(17.5, 40, 4.8, 5.4) & (t.mat == t.rampes.index(ARGENT)), ARGENT, 1)
    t.grille(14, 37, ["...G...", "G..H..G", ".G.H.G.", "..HHH..", ".GHHHG.", "ggggggg"], pal)
    _sourcils(t, ("severe", "leve", "fronce")[e], NOIR, 2, 0.8)
    return _fini(t, GOLD[3], [(74, 26, 40, GOLD[3], 0.4)], halo=False)


def _tresse(t):
    """Tresse sur l'épaule, brins en chevrons, nouée d'un ruban corail."""
    _bande(t, [(15, 34), (13, 46), (12.4, 60)], 4.0, BRUN, 1)
    for i in range(5):
        x, y = 14.5 - i * 0.5, 34 + i * 4.6
        _chevelure(t, [([(x + 4.6, y + 1.5), (x + 1.5, y + 4), (x - 1.5, y + 7.5)], 2.5, 2),
                       ([(x - 4.6, y - 1), (x - 1.5, y + 2), (x + 2, y + 5.5)], 2.6, 3)], BRUN, (0, 0, 1, 1))
    _chevelure(t, [([(12.4, 60), (11.6, 66), (10, 72)], 3.4, 3)], BRUN, (0, 0, 1, 1))
    _bande(t, [(9.4, 59.6), (15.4, 58.6)], 1.3, CORAIL, 3, (0, 1))


def _ines_toile(yeux, bouche, sourcils, iris):
    """Inès et AUBE partagent ce dessin au pixel près : seules l'expression et la lumière changent."""
    t = Toile()
    peau = _peau(SKIN_LIGHT, WHITE, 0.06)
    pal = _pal(peau, BRUN, iris, [peau[0], lerp_color(RED[1], peau[2], 0.5), lerp_color(RED[2], peau[4], 0.5)])
    pal["C"] = (CYAN, 3)
    t.peint(_forme((31, 3.5), (21, 5), (13.6, 12), (11.6, 23), (13, 34), (17, 43), (28, 44), (44, 46), (48.6, 40),
                   (50, 28), (49, 15), (42, 6)), BRUN, 1)
    _chevelure(t, [
        ([(27, 6), (15, 13), (13, 25), (17, 38)], 3.0, 2),
        ([(38, 7), (46, 16), (46, 30), (43, 46)], 2.6, 1),
        ([(38, 6), (47.6, 14), (48.4, 28), (46.6, 44)], 2.2, 2),
    ], BRUN)
    _buste(t, PAILLE, 3)
    t.peint(_forme((23, 38), (38, 40), (39, 47), (45, 50), (40, 62), (31, 64), (22, 62), (16, 51), (22, 47)), peau, 3)
    t.peint(_forme((23, 38), (38, 40), (38.5, 47), (32, 50), (23, 45)), peau, 2)
    # robe d'été, bretelles, gilet ouvert
    t.peint(_forme((17, 57), (45, 57), (46, 70), (16, 70), lisse=False), AZUR, 3)
    t.peint(_meche([(17, 57.6), (31, 58.6), (45, 57.6)], 0.9, 60)[0], AZUR, 4)
    _bande(t, [(19, 50), (20, 56), (20, 66)], 1.2, AZUR, 3)
    _bande(t, [(44, 50), (43, 57), (44, 66)], 1.2, AZUR, 2)
    for pts, ton in (([(16, 48), (14, 56), (16, 68)], 4), ([(46, 48), (49, 56), (47, 68)], 2)):
        _bande(t, pts, 1.6, PAILLE, ton)
    _tete(t, [(30, 9), (40, 12), (44.8, 20), (44.2, 27), (45, 32), (42.6, 38.5), (38.4, 44), (34.6, 46.6), (30, 45),
              (24, 40.5), (19.6, 34.5), (17.2, 27), (18, 16)], peau)
    _joues(t, peau, 36, 0.3)
    frange = [
        ([(33, 8), (21, 12), (18, 24), (18.5, 34)], 3.0, 3),
        ([(33, 8), (25, 13), (22, 19), (21, 26)], 3.0, 3),
        ([(34, 8), (31, 14), (26, 20), (24, 23)], 3.0, 3),
        ([(34, 8), (40, 13), (44, 19), (46, 32)], 3.0, 2),
        ([(34, 9), (37, 14), (41, 18), (43.5, 24)], 2.6, 3),
    ]
    _ombre_cheveux(t, frange, peau)
    _traits(t, pal, yeux, "mutin", bouche)
    t.peint(_ellipse(30.5, 20, 15.5, 14.5) & (YY < 13), BRUN, 3)
    t.peint(_forme((33, 9), (22, 11), (17.6, 22), (18, 33), (20.6, 26), (26, 20), (33, 13)), BRUN, 2)
    _chevelure(t, frange, BRUN)
    _tresse(t)
    t.lisse(BRUN)
    _sourcils(t, sourcils, BRUN, 1, 0.9)
    return t


def _ines(e):
    """Inès, 24 ans, sœur de Kael, vivante : tresse brune, gilet paille, robe bleue."""
    return _fini(_ines_toile(("tendre", "rire", "tendre_larme")[e], ("tendre", "eclat", "tremble")[e],
                             ("calme", "leve", "inquiet")[e], NOISETTE), MAGENTA[3])


HOLO = ramp("#0a2a52 #0f558a #1c92c8 #42d2f3 #a4f3f9 #fff8dc")


def _hologramme(im):
    """Passe un portrait en lumière : rampe cyan, or conservé, lignes de balayage, base qui se dissout."""
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    for y in range(PW):
        trame = y % 3 == 2
        if trame and y > 52 or y > 59 and y % 3 == 1:
            continue
        for x in range(PW):
            c = im.getpixel((x, y))
            if c[3]:
                if c not in GOLD:
                    c = HOLO[min(5, int((0.3 * c[0] + 0.55 * c[1] + 0.15 * c[2]) / 255 * 5.9))]
                out.putpixel((x, y), tuple(int(v * (0.86 if trame else 1)) for v in c[:3]) + (235,))
    return out


def _decale(im, y0, y1, dx, source=None):
    """Tranche en panne : bande horizontale décalée, avec ses fantômes magenta et cyan de part et d'autre."""
    bande = (source or im).crop((0, y0, PW, y1))
    im.paste((0, 0, 0, 0), (0, y0, PW, y1))
    for ecart, col in ((dx - 3, MAGENTA[2]), (dx + 3, CYAN[2])):
        im.paste(Image.new("RGBA", bande.size, col), (ecart, y0),
                 bande.getchannel("A").point(lambda a: 190 if a else 0))
    im.paste(bande, (dx, y0), bande)


def _aube(e):
    """AUBE, l'IA de la ville : le visage d'Inès en hologramme, trop souriant ; en panne, la vraie Inès affleure."""
    t = _ines_toile(("tendre", "fixe", "fixe")[e], ("tendre", "beate", "beate")[e], ("calme", "leve", "leve")[e],
                    GOLD[1:])
    im = _hologramme(_fini(t, GOLD[4]))
    if e == WORRIED:
        for y0, y1, dx in ((7, 10, -4), (17, 19, 5), (45, 47, -6), (52, 55, 4)):
            _decale(im, y0, y1, dx)
        _decale(im, 25, 35, 2, _ines(WORRIED))
    glow_on_empty(im, 30, 28, 31, 34, CYAN[2], 90)
    return im


def _achour(e):
    """Mme Achour, 74 ans : petite, chignon blanc, grosses lunettes, cardigan bordeaux, cabas vichy."""
    t = Toile()
    peau = _peau(SKIN_MEDIUM, SKIN_LIGHT[2], 0.35)
    pal = _pal(peau, NOIR, [NOIR[0], SKIN_DARK[0], SKIN_DARK[2], SKIN_MEDIUM[1]], [peau[0],
            lerp_color(RED[1], peau[2], 0.65), lerp_color(RED[2], peau[4], 0.6)])
    t.peint(_ellipse(25, 9.5, 7, 6), NEIGE, 2)
    _chevelure(t, [([(19, 10), (24, 4), (31, 8)], 1.8, 3), ([(20, 13), (26, 8.5), (30, 12)], 1.8, 3)], NEIGE,
               (0, 0, 1, 1))
    t.peint(_forme((22, 13), (17, 20), (17, 33), (22, 46), (40, 46), (46, 34), (45, 21), (36, 13)), NEIGE, 1)
    _buste(t, BORDEAUX, 3, ((30, 53), (40, 53), (49, 55), (55, 60), (57, 68), (57, 72), (5, 72), (5, 67), (8, 60),
                            (13, 55.5), (21, 53)))
    _pli(t, [(14, 58), (17, 63), (16, 70)], 0.8, BORDEAUX)
    t.peint(_forme((24, 46), (37, 47), (38, 54), (31, 58), (24, 54)), peau, 2)
    for pts, ton in (([(22, 53), (26, 60), (30, 68)], 3), ([(40, 53), (36, 60), (32, 68)], 2)):
        _bande(t, pts, 2.2, BORDEAUX, ton)
    t.peint(_forme((22, 52), (30, 57), (28, 62), (21, 58), lisse=False), NEIGE, 4, (1, 1))
    t.peint(_forme((40, 52), (31, 57), (34, 62), (41, 58), lisse=False), NEIGE, 3, (1, 1))
    # anse du cabas vichy
    anse = _bande(t, [(46, 53.6), (48.6, 60), (48, 70)], 3.0, NEIGE, 4)
    carreaux = (np.floor(XX / 2) % 2 == 0) + (np.floor(YY / 2) % 2 == 0).astype(int)
    t.peint(anse & (carreaux == 1), CORAIL, 5)
    t.peint(anse & (carreaux == 2), CORAIL, 3)
    _tete(t, [(30, 17), (38.6, 19), (43.4, 26), (43, 32), (44.4, 37), (43, 43), (38.6, 48), (33.6, 50), (27.6, 48.6),
              (22, 44.5), (19, 38), (17.8, 32), (18.8, 24)], peau)
    _joues(t, peau, 42, 0.25)
    _oreille(t, 18.5, 37.5, peau)
    haut = [
        ([(39, 18), (45, 24), (45, 36)], 2.6, 2),
        ([(27, 13), (17, 17), (15.5, 28), (18, 36)], 3.2, 3),
        ([(28, 13), (20, 18), (18.5, 27)], 3.2, 3),
        ([(29, 13), (30, 17), (24, 23)], 3.2, 3),
        ([(29, 13), (38, 15), (44, 24)], 3.6, 3),
    ]
    _ombre_cheveux(t, haut, peau)
    # rides du front, sillons du nez à la bouche
    t.grille(27, 26, ["333333", "", ".33333"], pal)
    t.grille(28, 42, ["..2", ".2", ".2", "2"], pal)
    t.grille(41, 43, ["2", "2", "2"], pal)
    _traits(t, pal, ("ride", "ride_rire", "ride_effroi")[e], "rond", ("close", "eclat", "stupeur")[e], 5)
    _chevelure(t, haut, NEIGE, (0, 0, 1, 1))
    t.lisse(NEIGE)
    # grosses lunettes : reflet en travers du verre, monture
    for cx, rx in ((25, 6.8), (39.4, 5.8)):
        verre = _ellipse(cx, 35, rx, 6.8)
        t.monte(verre & (np.abs(XX + YY - cx - 30.5) < 1.2), 1)
        monture = verre & ~_ellipse(cx, 35, rx - 1.2, 5.6)
        t.peint(monture, BORDEAUX, 1)
        t.monte(monture & (XX + YY < cx + 35), 2)
    t.peint(_forme((31, 33.6), (34, 33.6), (34, 35), (31, 35), lisse=False), BORDEAUX, 2)
    _sourcils(t, ("calme", "leve", "inquiet")[e], NEIGE, 2, 0.9, 3)
    if e == WORRIED:
        # main contre la joue
        _bande(t, [(19, 60), (16, 70)], 5.4, BORDEAUX, 4)
        t.peint(_forme((15, 42), (18.6, 39.6), (24, 41), (26, 48), (24, 54), (16, 53)), peau, 2)
        t.peint(_gonfle(_ellipse(20.4, 53, 4.6, 4.8)), peau, 1)
        t.peint(_ellipse(20.4, 53, 4.6, 4.8), peau, 4)
        _doigts(t, peau, 4, [[(17.4, 52), (15.8, 46), (17, 40.6)], [(19.6, 51), (18.8, 44.6), (20.2, 39.4)],
                             [(22, 51), (21.8, 45), (23.4, 40.6)], [(23.6, 53), (26, 49.6), (27.8, 46)]])
    return _fini(t, CYAN[2])


def _tomas(e):
    """Tomas, 39 ans, livreur épuisé : casque VITE, poncho fluo, barbe de trois jours."""
    t = Toile()
    peau = _peau([lerp_color(a, c, 0.35) for a, c in zip(SKIN_LIGHT, SKIN_MEDIUM)])
    pal = _pal(peau, NOIR, [NOIR[0], STEEL[1], STEEL[2], STEEL[3]])
    t.peint(_forme((23, 38), (38, 40), (39, 54), (30, 60), (22, 54)), peau, 2)
    _buste(t, CITRON, 3, ((29, 46), (41, 47), (51, 51), (59, 57), (63, 66), (63, 70), (-1, 70), (-1, 66), (3, 57),
                          (10, 51), (19, 47)))
    _pli(t, [(19, 53), (13, 60), (12, 68)], 0.9, CITRON)
    _pli(t, [(41, 55), (46, 61), (46, 68)], 0.9, CITRON)
    _bande(t, [(-2, 62.4), (20, 61), (44, 61), (66, 62.4)], 1.7, STEEL, 4, (0, 1))
    _bande(t, [(16, 47), (22, 53), (31, 55.5), (40, 53), (46, 47)], 3.4, CITRON, 3, (1, 2), 0.8)
    face = _tete(t, [(30, 10), (40, 13), (44.6, 21), (43.8, 28), (45.2, 33), (44, 40), (41, 46), (36.4, 49), (30, 48.4),
                     (24, 44.4), (20, 37), (17.6, 28), (18.5, 17)], peau)
    barbe = _forme((16, 30), (20.4, 33), (23, 38), (27.4, 41), (30, 38.4), (35, 38.2), (39, 40.6), (43, 36), (47, 34),
                   (46, 52), (16, 52))
    t.teint(face & barbe, peau, [lerp_color(c, STEEL[1], 0.26) for c in peau])
    _oreille(t, 18.5, 32.5, peau)
    _traits(t, pal, ("las", "plisse", "effroi")[e], "busque", ("trait", "rire", "stupeur")[e], 1)
    _chevelure(t, [([(20, 19), (19.4, 25), (19.6, 32)], 1.7, 1), ([(44, 19), (44.6, 24), (44.4, 30)], 1.6, 1),
                   ([(31, 18), (28, 21), (24, 23)], 1.8, 2), ([(34, 18), (35, 21), (38, 23)], 1.6, 1)], NOIR, (0, 0, 1,
                           1))
    # sangle, coque, visière relevée, V de VITE
    _bande(t, [(19.5, 23), (21.6, 37), (26, 45), (34, 49.6)], 0.9, INDIGO, 1)
    coque = _forme((30, 2.1), (41, 3.6), (48, 10.6), (49, 20), (40, 19), (30, 18.6), (20, 19.6), (12, 23.6), (11.4, 12),
                   (18, 3.6))
    _bombe(t, coque, 30, 17, 21, 19, FLUO, 0)
    t.monte(_meche([(17, 9), (19, 6), (22, 4)], 1.0)[0], 1)
    visiere = _forme((14, 14), (22, 11.6), (32, 11), (42, 11.6), (49, 14), (51.6, 19.6), (42, 17.4), (32, 16.8),
                     (22, 17.6), (12.4, 21.6))
    t.peint(visiere, INDIGO, 1, (0, 2))
    t.monte(visiere & ~_dec(visiere, 0, 1), 2)
    t.monte(visiere & (np.abs(XX - YY - 9) < 1.6), 2)
    t.grille(26, 3, VITE, pal)
    _sourcils(t, ("calme", "leve", "inquiet")[e], NOIR, 1, 1.2, 1)
    return _fini(t, MAGENTA[2])


PLUME = ramp("#080816 #151a38 #232b56 #37458a #6676c8 #a3aef4")
OS = ramp("#2f2850 #6f668a #aaa2b4 #d8d0ce #f3eee4 #ffffff")

# Fissures du masque : les premières toujours dorées, les autres seulement quand Nocturne s'embrase.
FELURES = [
    [(27, 13), (28, 16), (26, 19), (28, 23)],
    [(28, 32), (26, 36), (29, 39), (27, 44)],
    [(40, 16), (38, 18), (40, 22)],
    [(26, 19), (23, 20), (21, 24)],
    [(29, 39), (33, 41), (34, 45)],
    [(46, 24), (49, 28), (47, 33)],
    [(28, 16), (32, 15), (33, 13)],
]
VEINES = [[(9, 47), (13, 51), (11, 56), (16, 62)], [(48, 50), (45, 54), (49, 58), (47, 63)],
          [(24, 52), (27, 56), (25, 61)]]
BRAISES = [(7, 40), (12, 10), (47, 9), (53, 21), (58, 14), (54, 47), (1, 21), (61, 30), (44, 3), (9, 33)]


def _plumes(t, plumes):
    """Plumes tuilées : bord éclairé, rachis clair, pointe franche."""
    for pts, larg, ton in plumes:
        m, pos, u = _meche(pts, larg, 3.0)
        t.peint(m, PLUME, ton + (u < -0.5).astype(int) - (u > 0.45).astype(int) + ((np.abs(u) < 0.2) & (pos > 0.35)),
                (1, 1))


def _manteau(t):
    """Manteau de Nocturne : trois rangs de plumes, du bas vers le col."""
    for y, n, long, ton in ((55, 8, 15, 1), (48, 7, 13, 2), (41, 6, 12, 2)):
        ecart = 64 / n * (0.72 if y == 41 else 1.0)
        for x in sorted((30 + (i - (n - 1) / 2) * ecart for i in range(n)), key=lambda x: -abs(x - 30)):
            d, bas = x - 30, abs(x - 30)
            _plumes(t, [([(x, y + bas * 0.12), (x + d * 0.1, y + long * 0.5 + bas * 0.1),
                          (x + d * 0.28, y + long + bas * 0.06)], ecart * 0.7, ton)])


def _nocturne(e):
    """Nocturne, le passeur : plumes, masque de corbeau fêlé d'or ; droit, tête penchée, fissures ardentes."""
    t = Toile()
    ardent = e == WORRIED
    a = np.radians((0, 20, 0)[e])

    def tete(*pts):
        return [(30 + (x - 30) * np.cos(a) - (y - 44) * np.sin(a),
                 44 + (x - 30) * np.sin(a) + (y - 44) * np.cos(a)) for x, y in pts]

    _plumes(t, [(tete((26, 18), ((26 + x) / 2 - 1, (18 + y) / 2 - 2.5), (x, y)), larg, ton) for x, y, larg, ton in (
        (2, 36, 3.4, 1), (3, 27, 3.4, 1), (39, 2, 3.0, 2), (2, 17, 3.6, 2), (30, 0, 3.2, 2), (5, 7, 3.8, 2), (16, 1,
                3.8, 3))])
    _manteau(t)
    if ardent:
        for veine in VEINES:
            _fele(t, _ligne(*veine), PLUME)
    t.peint(_forme(*tete((30, 9), (41, 13), (47, 24), (45, 38), (36, 49), (25, 48), (16, 38), (14, 24), (19, 13))),
            PLUME, 0)
    # masque d'os : crâne, puis bec
    _bombe(t, _forme(*tete((30, 12), (39, 14.6), (44, 21), (45.6, 27), (43, 36), (39.6, 43), (33, 47.6), (25.6, 44),
                           (20.6, 35), (19.4, 25), (22.6, 16))), *tete((30, 27))[0], 16, 21, OS, 1)
    t.peint(_forme(*tete((38, 24.4), (44, 22.4), (53, 27), (59.6, 34.6), (61, 45), (56.4, 40.6), (49, 38.6), (42, 40),
                         (38, 36))), OS, 4, (-1, 2), 0.9)
    t.monte(_forme(*tete((38, 34), (49, 34.4), (57, 38), (61, 45), (56.4, 40.6), (49, 38.6), (42, 40), (38, 38))), -2,
            OS)
    t.monte(_meche(tete((40, 24.6), (52, 28), (59, 36)), 0.8, 20)[0], 1, OS)
    t.peint(_meche(tete((40, 35.6), (49, 34.8), (58, 39.4)), 0.7, 20)[0], OS, 0)
    t.peint(_meche(tete((46, 28.4), (49.6, 30)), 0.6, 20)[0], OS, 1)
    # orbites et braises des yeux
    for orbite, oeil, rx, ry in (
        (((21.6, 27.6), (26, 23.6), (32.6, 24.8), (35, 29), (30.6, 32.6), (24.6, 32)), (29.2, 28.2), 2.7, 2.3),
        (((38.2, 25.6), (41.6, 22.4), (44.6, 24.4), (44, 28.6), (40, 30)), (41.6, 26.2), 1.7, 2.0),
    ):
        trou = _forme(*tete(*orbite))
        t.monte(_dec(trou, 1, 2) | _dec(trou, -1, 1), -1, OS)
        t.monte(_dec(trou, 0, -1), 1, OS)
        t.peint(trou, PLUME, 0)
        x, y = tete(oeil)[0]
        t.peint(_ellipse(x, y, rx, ry), GOLD, 2)
        t.peint(_ellipse(x - 0.2, y - 0.2, rx * 0.6, ry * 0.6), GOLD, 4)
    if ardent:
        t.monte(t.mat == t.rampes.index(OS), -2)
    fentes = np.zeros((PW, PW), bool)
    for trait in FELURES if ardent else FELURES[:3]:
        fentes |= _ligne(*tete(*trait))
    _fele(t, fentes, OS, ardent)
    im = _fini(t, VIOLET[3], [(*p, 18 if ardent else 8, GOLD[2], 0.4) for p in tete((29, 28), (41.6, 26))], halo=ardent)
    if ardent:
        for i, braise in enumerate(BRAISES):
            im.putpixel(braise, GOLD[3 + i % 2])
    return im


PORTRAITS = {"kael": _kael, "orso": _orso, "mira": _mira, "sahar": _sahar, "lou": _lou, "eve": _eve, "ines": _ines,
             "aube": _aube, "achour": _achour, "tomas": _tomas, "nocturne": _nocturne}


def build_all(root: str) -> None:
    """Écrit assets/portraits/<id>.png : trois expressions de 64x64 côte à côte."""
    dossier = os.path.join(root, "assets", "portraits")
    os.makedirs(dossier, exist_ok=True)
    for nom, dessine in PORTRAITS.items():
        strip([dessine(e) for e in (NEUTRAL, HAPPY, WORRIED)], PW, PW).save(os.path.join(dossier, f"{nom}.png"))


if __name__ == "__main__":
    build_all(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
