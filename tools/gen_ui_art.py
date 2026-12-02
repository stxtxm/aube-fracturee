"""Icônes d'interface (20 x 16x16) et bulles d'émotion (8 x 16x16)."""

import math
import os

from PIL import Image

from art_common import rgba, lerp_color, put_px, fill_ellipse, add_outline

HERE = os.path.dirname(os.path.abspath(__file__))

S = 16
OUTLINE = rgba("#211612")

PAL = {
    "w": rgba("#ffffff"),
    "g": rgba("#d4e6f0"), "G": rgba("#8fb0c4"),
    "c": rgba("#c08a52"), "C": rgba("#7a5232"),
    "R": rgba("#e2453c"), "r": rgba("#a32a2a"), "L": rgba("#ff8a7a"),
    "M": rgba("#b81e3c"), "m": rgba("#6e1024"), "N": rgba("#f0607a"),
    "E": rgba("#4cc25a"), "e": rgba("#26803a"), "F": rgba("#a6f08a"),
    "Y": rgba("#f2c14e"), "y": rgba("#b07c22"), "Z": rgba("#fff0a0"), "O": rgba("#ff9a3a"),
    "S": rgba("#c8d4e2"), "s": rgba("#7d8ca4"), "T": rgba("#f4f8fc"),
    "U": rgba("#3f7fd6"), "u": rgba("#264f96"), "I": rgba("#9cd0ff"),
    "H": rgba("#8a5a34"), "h": rgba("#563620"), "J": rgba("#b07a4a"),
    "A": rgba("#a8663a"), "a": rgba("#6e3e22"), "Q": rgba("#d09060"),
    "P": rgba("#2f4573"), "p": rgba("#1c2a4a"), "X": rgba("#5470aa"),
    "K": rgba("#ff7fa6"), "k": rgba("#c2406e"),
    "D": rgba("#ffaa86"), "d": rgba("#c8645a"), "f": rgba("#ffe2cc"),
    "W": rgba("#f4e8cc"), "q": rgba("#c8ae84"),
    "V": rgba("#e8dccb"), "v": rgba("#a89a86"),
}


def _grid(rows, pal=PAL):
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    assert len(rows) == S and all(len(r) == S for r in rows), rows
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != ".":
                img.putpixel((x, y), pal[ch])
    return img


def _mirror(left_rows, swap):
    """Construit une icône symétrique à partir de la moitié gauche (8 colonnes), ombrage échangé à droite."""
    rows = []
    for r in left_rows:
        right = "".join(swap.get(ch, ch) for ch in reversed(r))
        rows.append(r + right)
    return rows


# ---------------------------------------------------------------- dessins

POTION = [
    "................",
    "................",
    "......cccc......",
    "......CCCC......",
    ".......gG.......",
    "......gggG......",
    ".....LRRRRr.....",
    "....LwRRRRRr....",
    "....LwRRRRRr....",
    "....RRRRRRRr....",
    "....RRRRRRrr....",
    ".....RRRRrr.....",
    "......rrrr......",
    "................",
    "................",
    "................",
]

POTION_BIG = [
    "................",
    "......cccc......",
    "......CCCC......",
    ".......gG.......",
    "......gggG......",
    ".....NMMMMm.....",
    "...NNMMMMMMmm...",
    "..NNwMMMMMMMmm..",
    "..NwwMMMMMMMMm..",
    "..NwMMMMMMMMMm..",
    "..MMMMMMMMMMmm..",
    "..MMMMMMMMMmmm..",
    "...MMMMMMMmmm...",
    "....mmmmmmmm....",
    "................",
    "................",
]

ANTIDOTE = [
    "................",
    "................",
    "......cccc......",
    "......CCCC......",
    ".......gG.......",
    ".......gG.......",
    "......FEEe......",
    ".....FEEEEe.....",
    ".....FwEEEe.....",
    ".....EwWWEe.....",
    ".....EWFWEe.....",
    ".....EEWWEe.....",
    ".....EEEEee.....",
    "......eeee......",
    "................",
    "................",
]

VIAL = [
    "................",
    "...........Z....",
    "..........ZwZ...",
    "......cc...Z....",
    "......CC........",
    "......gG........",
    ".....gZYG.......",
    ".....ZwYy.......",
    ".....ZwYy.......",
    ".....YZYy.......",
    ".....YYYy.......",
    ".....YYyy.......",
    "......yy........",
    "................",
    "..Z.............",
    "................",
]

VEST = [
    "................",
    "................",
    "...QQa....QAa...",
    "..QQAa....QAAa..",
    "..QAAAa..aAAAa..",
    "..QAAAAaaAAAAa..",
    "..QAAAAAAAAAAa..",
    "..QAAAaYYaAAAa..",
    "..QAAAAAAAAAAa..",
    "..QAAAaYYaAAAa..",
    "..QAAAAAAAAAAa..",
    "..QAAAAAAAAAAa..",
    "..aaaaaaaaaaaa..",
    "................",
    "................",
    "................",
]

COAT_LEFT = [
    "........",
    "........",
    "....XXPY",
    "...XXPPY",
    "..XXPPPY",
    ".XXXPPPY",
    ".XXPPPPY",
    ".XXPPPPY",
    ".XXPPPPY",
    ".YY.PPPY",
    "....PPPY",
    "....PPPY",
    "....YYYY",
    "........",
    "........",
    "........",
]

CHARM = [
    "................",
    "...y........y...",
    "....y......y....",
    ".....y....y.....",
    "......y..y......",
    ".......YY.......",
    "....KKKYYKKK....",
    "...KwKKKKKKKk...",
    "...KwKKKKKKKk...",
    "...KKKKKKKKkk...",
    "....KKKKKKkk....",
    ".....KKKKkk.....",
    "......KKkk......",
    ".......kk.......",
    "................",
    "................",
]

SHARD = [
    "................",
    ".........f......",
    "........fD......",
    ".......fDDd.....",
    ".......fwDd.....",
    "......fDwDdd....",
    "......fDDDdd....",
    ".....fDDwDdd....",
    ".....fDDDDdd....",
    "....fDDDDdd.....",
    "....fDDDDdd.....",
    ".....fDDDd......",
    ".....fDDd.......",
    "......fd........",
    "................",
    "................",
]

HEART = [
    "................",
    "................",
    "................",
    "...RRRR..RRRR...",
    "..RLLRRRRRRRRr..",
    "..RLwRRRRRRRRr..",
    "..RLRRRRRRRRRr..",
    "..RRRRRRRRRRrr..",
    "...RRRRRRRRrr...",
    "....RRRRRRrr....",
    ".....RRRRrr.....",
    "......RRrr......",
    ".......rr.......",
    "................",
    "................",
    "................",
]

SHIELD = [
    "................",
    "..SSSSSSSSSSss..",
    "..SUUUUUUUUUus..",
    "..SUIUUUUUUUus..",
    "..SUIUUYYUUUus..",
    "..SUUUYZZYUUus..",
    "..SUUUYZZYUUus..",
    "..SUUUUYYUUuus..",
    "...SUUUUUUUus...",
    "...SUUUUUUuus...",
    "....SUUUUuus....",
    ".....SUUuus.....",
    "......Suus......",
    ".......ss.......",
    "................",
    "................",
]

BOOT = [
    "................",
    "................",
    ".......JHHHh....",
    ".......JHHHh....",
    ".......cccCC....",
    ".......JHHHh....",
    ".......JHHHh....",
    ".......JHHHHh...",
    ".......JHHHHHh..",
    ".......JHHHHHHh.",
    ".......JHHHHHHh.",
    ".......hhhhhhhh.",
    "................",
    "................",
    "................",
    "................",
]

BAG = [
    "................",
    "................",
    "......Q..a......",
    "......QAAa......",
    ".......Aa.......",
    "......yYYy......",
    ".....QAAAAa.....",
    "....QAAAAAAa....",
    "...QAAAAAAAAa...",
    "...QAAAYYAAAa...",
    "...QAAYZYyAAa...",
    "...QAAAyyAAaa...",
    "....aAAAAAaa....",
    ".....aaaaaa.....",
    "................",
    "................",
]

SCROLL = [
    "................",
    "...WWWWWWWWWq...",
    "...qWWWWWWWqq...",
    "....WWWWWWWq....",
    "....WqqqqqWq....",
    "....WWWWWWWq....",
    "....WqqqqWWq....",
    "....WWWWWWWq....",
    "....WqqqqqWq....",
    "....WWWWWWWq....",
    "....WqqqRRWq....",
    "....WWWWRrWq....",
    "...WWWWWWWWWq...",
    "...qWWWWWWWqq...",
    "................",
    "................",
]

PERSON = [
    "................",
    "......VVVv......",
    ".....VwVVVv.....",
    ".....VVVVVv.....",
    ".....VVVVVv.....",
    ".....VVVVVv.....",
    "......VVvv......",
    "................",
    ".....VVVVVv.....",
    "...VwVVVVVVvv...",
    "..VwVVVVVVVVvv..",
    "..VVVVVVVVVVvv..",
    "..VVVVVVVVVVvv..",
    "..vvvvvvvvvvvv..",
    "................",
    "................",
]


def _sword(blade, blade_l, blade_d, guard, guard_d, grip, length=8, gem=None, ox=0, oy=0):
    """Épée en diagonale (pointe en haut à droite) ; renvoie le calque sans contour."""
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    bx, by = 6 + ox, 9 + oy
    for i in range(length):
        put_px(img, bx + i, by - i, blade)
        put_px(img, bx - 1 + i, by - i, blade_l)
        put_px(img, bx + i, by + 1 - i, blade_d)
    put_px(img, bx + length, by - length, blade_l)
    for t in range(-2, 4):
        put_px(img, bx - 1 + t, by + t - 1, guard if t < 1 else guard_d)
    put_px(img, bx - 2, by + 1, grip)
    put_px(img, bx - 3, by + 2, grip)
    put_px(img, bx - 2, by + 2, lerp_color(grip, rgba("#000000"), 0.3))
    put_px(img, bx - 4, by + 3, guard)
    put_px(img, bx - 4, by + 4, guard_d)
    put_px(img, bx - 5, by + 3, guard_d)
    if gem is not None:
        # gemme sertie au centre de la garde + pommeau assorti
        put_px(img, bx - 1, by, gem)
        put_px(img, bx, by + 1, gem)
        put_px(img, bx - 1, by + 1, PAL["I"])
        put_px(img, bx - 4, by + 3, gem)
        put_px(img, bx - 4, by + 4, PAL["u"])
    return img


def _icon_sword():
    return add_outline(_sword(rgba("#d8a050"), rgba("#f6d08a"), rgba("#a06a2a"), PAL["Y"], PAL["y"], PAL["H"]), OUTLINE)


def _icon_sword2():
    return add_outline(_sword(PAL["S"], PAL["T"], PAL["s"], PAL["s"], rgba("#4a5468"), PAL["P"], length=9,
                              gem=PAL["U"], ox=-1, oy=1), OUTLINE)


def _icon_attack():
    a = _sword(PAL["S"], PAL["T"], PAL["s"], PAL["Y"], PAL["y"], PAL["H"], length=7, ox=0, oy=1)
    b = a.transpose(Image.FLIP_LEFT_RIGHT)
    b.alpha_composite(a)
    return add_outline(b, OUTLINE)


def _icon_coin():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    fill_ellipse(img, 8, 8, 6.5, 6.5, PAL["y"])
    fill_ellipse(img, 7.6, 7.6, 5.8, 5.8, PAL["Y"])
    fill_ellipse(img, 8, 8, 3.6, 3.6, PAL["y"])
    fill_ellipse(img, 7.8, 7.8, 2.8, 2.8, PAL["Y"])
    for x, y in ((4, 5), (5, 4), (6, 3), (4, 6)):
        put_px(img, x, y, PAL["Z"])
    put_px(img, 7, 7, PAL["Z"])
    put_px(img, 7, 6, PAL["Z"])
    return add_outline(img, OUTLINE)


def _icon_star():
    """Soleil-étoile : quatre longs rayons, quatre courts, cœur blanc."""
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    for y in range(S):
        for x in range(S):
            dx, dy = x + 0.5 - 8, y + 0.5 - 8
            r = math.hypot(dx, dy)
            th = math.atan2(dy, dx)
            rad = 3.4 + 4.0 * max(0.0, math.cos(4 * th)) ** 10 + 2.2 * max(0.0, -math.cos(4 * th)) ** 10
            if r <= rad:
                if r < 1.6:
                    c = PAL["w"]
                elif r < 3.0:
                    c = PAL["Z"]
                elif r > rad - 1.3 and r > 4.2:
                    c = PAL["O"]
                else:
                    c = PAL["Y"] if dx + dy < 1.5 else PAL["y"]
                img.putpixel((x, y), c)
    return add_outline(img, OUTLINE)


def _icon_gear():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    for y in range(S):
        for x in range(S):
            dx, dy = x + 0.5 - 8, y + 0.5 - 8
            r = math.hypot(dx, dy)
            th = math.atan2(dy, dx)
            tooth = math.cos(8 * th) > 0.15
            if r <= (6.6 if tooth else 5.0) and r >= 2.0:
                lit = dx + dy < -1.0
                c = rgba("#c0c8d4") if lit else (rgba("#5e6472") if dx + dy > 2.5 else rgba("#8d95a6"))
                if 2.0 <= r < 3.0:
                    c = rgba("#5e6472")
                img.putpixel((x, y), c)
    return add_outline(img, OUTLINE)


def _icon_run():
    img = add_outline(_grid(BOOT), OUTLINE)
    for y, x0, x1 in ((5, 2, 5), (7, 1, 5), (9, 3, 5)):
        for x in range(x0, x1 + 1):
            put_px(img, x, y, rgba("#cfefff") if x > x0 else rgba("#8fd3ff"))
    return img


def _icon_vial():
    img = add_outline(_grid(VIAL), OUTLINE)
    # halo doré : la fiole luit
    for y in range(S):
        for x in range(S):
            if img.getpixel((x, y))[3] == 0:
                d = math.hypot(x + 0.5 - 7.5, y + 0.5 - 9.5)
                if d < 5.5:
                    put_px(img, x, y, rgba("#ffd257", int(110 * (1 - d / 5.5))))
    return img


def _icon_coat():
    rows = _mirror(COAT_LEFT, {"X": "p", "P": "P"})
    rows[5] = rows[5][:9] + "Y" + rows[5][10:]
    rows[8] = rows[8][:9] + "Y" + rows[8][10:]
    return add_outline(_grid(rows), OUTLINE)


def _icon(rows):
    return add_outline(_grid(rows), OUTLINE)


ICONS = [
    ("potion", lambda: _icon(POTION)),
    ("potion_big", lambda: _icon(POTION_BIG)),
    ("antidote", lambda: _icon(ANTIDOTE)),
    ("vial", _icon_vial),
    ("sword", _icon_sword),
    ("sword2", _icon_sword2),
    ("armor", lambda: _icon(VEST)),
    ("armor2", _icon_coat),
    ("charm", lambda: _icon(CHARM)),
    ("shard", lambda: _icon(SHARD)),
    ("coin", _icon_coin),
    ("heart", lambda: _icon(HEART)),
    ("star", _icon_star),
    ("attack", _icon_attack),
    ("shield", lambda: _icon(SHIELD)),
    ("run", _icon_run),
    ("bag", lambda: _icon(BAG)),
    ("scroll", lambda: _icon(SCROLL)),
    ("gear", _icon_gear),
    ("person", lambda: _icon(PERSON)),
]


def build_icons(path: str) -> None:
    sheet = Image.new("RGBA", (S * len(ICONS), S), (0, 0, 0, 0))
    for i, (_, fn) in enumerate(ICONS):
        sheet.alpha_composite(fn(), (i * S, 0))
    sheet.save(path)


# ---------------------------------------------------------------- émotes

BUBBLE = [
    "................",
    "................",
    "...wwwwwwwwww...",
    "..wwwwwwwwwwww..",
    "..wwwwwwwwwwww..",
    "..wwwwwwwwwwww..",
    "..wwwwwwwwwwww..",
    "..wwwwwwwwwwww..",
    "..wwwwwwwwwwww..",
    "..wwwwwwwwwwww..",
    "...wwwwwwwwww...",
    "......www.......",
    ".......w........",
    "................",
    "................",
    "................",
]

EMOTE_SYMBOLS = {
    "exclaim": [
        (7, 3, "RR"), (7, 4, "RR"), (7, 5, "RR"), (7, 6, "rr"), (7, 7, "rr"), (7, 9, "RR"),
    ],
    "question": [
        (6, 3, "UUUU"), (5, 4, "UU"), (9, 4, "UU"), (9, 5, "UU"), (8, 6, "UU"), (7, 7, "uU"), (7, 9, "UU"),
    ],
    "dots": [(3, 6, "ss"), (3, 7, "ss"), (7, 6, "ss"), (7, 7, "ss"), (11, 6, "ss"), (11, 7, "ss")],
    "note": [
        (6, 3, "PPPPPP"), (6, 4, "P....P"), (6, 5, "P....P"), (6, 6, "P....P"), (6, 7, "P...XP"),
        (4, 8, "XPP..PPP"), (4, 9, "PPp..PPp"),
    ],
    "heart": [
        (5, 3, "RR..RR"), (4, 4, "RLRRRRRr"), (4, 5, "RLRRRRRr"), (5, 6, "RRRRrr"), (6, 7, "RRrr"), (7, 8, "rr"),
    ],
    "anger": [
        (5, 3, "R...R"), (4, 4, "RR...RR"), (4, 7, "RR...RR"), (5, 8, "R...R"),
    ],
    "sweat": [
        (7, 3, "UU"), (6, 4, "UIUU"), (5, 5, "UIwUUu"), (5, 6, "UIUUUu"), (5, 7, "UUUUuu"), (6, 8, "UUuu"),
    ],
    "sparkle": [
        (6, 2, "Y"), (6, 3, "Y"), (5, 4, "YZY"), (3, 5, "YYZwZYY"), (5, 6, "YZY"), (6, 7, "Y"), (6, 8, "Y"),
        (11, 6, "Y"), (10, 7, "YZY"), (11, 8, "Y"),
    ],
}
EMOTE_ORDER = ["exclaim", "question", "dots", "note", "heart", "anger", "sweat", "sparkle"]


def _emote(name):
    img = add_outline(_grid(BUBBLE), OUTLINE)
    for x, y, run in EMOTE_SYMBOLS[name]:
        for i, ch in enumerate(run):
            if ch != ".":
                img.putpixel((x + i, y), PAL[ch])
    return img


def build_emotes(path: str) -> None:
    sheet = Image.new("RGBA", (S * len(EMOTE_ORDER), S), (0, 0, 0, 0))
    for i, name in enumerate(EMOTE_ORDER):
        sheet.alpha_composite(_emote(name), (i * S, 0))
    sheet.save(path)


def build_all(root: str) -> None:
    ui = os.path.join(root, "assets", "ui")
    os.makedirs(ui, exist_ok=True)
    build_icons(os.path.join(ui, "icons.png"))
    build_emotes(os.path.join(ui, "emotes.png"))


if __name__ == "__main__":
    build_all(os.path.dirname(HERE))
