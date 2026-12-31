#!/usr/bin/env python3
"""Génère l'icône du jeu : master vectoriel + calques adaptatifs Android + PNG.

Tout part d'une seule source (les calques ci-dessous) pour que l'icône du projet,
les icônes Android (adaptive icons) et celles du paquet RPM restent identiques.

    python3 tools/gen_icon.py            # SVG toujours, PNG si rsvg-convert existe
    python3 tools/gen_icon.py --png-only # sans régénérer les SVG

Les PNG sont versionnés : la CI et l'export Android n'ont besoin d'aucun rendu SVG.
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ANDROID_DIR = ROOT / "packaging" / "android"
RPM_DIR = ROOT / "packaging" / "rpm"
ICON_SVG = ROOT / "icon.svg"

CANVAS = 512
CENTER = CANVAS / 2

# Une icône adaptative Android ne montre que le cercle central (66/108 de la
# largeur) : on y ramène le soleil, la fissure et ses reflets, la pointe de la
# fissure étant volontairement coupée par le masque du lancement. Ciel, mer, ville
# et horizon débordent du canvas pour remplir le calque une fois l'œuvre réduite.
ADAPTIVE_SCALE = 0.74
ADAPTIVE_ANCHOR_Y = 252.0  # centre visuel de l'œuvre, ramené au centre du canvas

SUN_X, SUN_Y, SUN_R = 256, 240, 164
SUN_STOPS = ["0 #fff3cf", "0.25 #ffd06e", "0.55 #ff8436", "0.78 #ff4a6a", "1 #f0358f"]
HORIZON = 352
# Bandes du soleil synthwave (haut, bas) : les vides s'épaississent vers l'horizon.
BANDS = [(SUN_Y - SUN_R, 222), (234, 260), (276, 298), (318, HORIZON + 20)]
# Fissure de haut en bas : x, y, demi-largeur du vide entre les deux moitiés.
CRACK = [
    (322, 30, 1), (300, 90, 10), (320, 132, 15), (264, 196, 20),
    (290, 232, 19), (230, 292, 16), (248, 318, 13), (220, HORIZON + 20, 11),
]
# Reflets sur l'eau : y, demi-largeur, épaisseur ; la fissure s'y reflète, écrasée.
RIPPLES = [(370, 122, 11), (391, 104, 10), (411, 84, 9), (430, 62, 8), (447, 36, 7)]
MIRROR = 0.3
STARS = [(70, 92, 2.4), (136, 48, 1.8), (416, 74, 2.2), (456, 168, 1.8), (48, 196, 1.6), (384, 30, 1.5), (30, 290, 1.6)]
# Port-Brumaire à contre-jour : x, largeur, hauteur des immeubles ; antennes et grue de quai.
SKYLINE = [
    (-110, 60, 40), (-52, 36, 66), (-18, 46, 34), (26, 30, 58), (54, 34, 38), (86, 22, 70), (106, 30, 28),
    (376, 34, 32), (408, 26, 78), (432, 40, 44), (470, 28, 62), (496, 44, 36), (538, 34, 56), (570, 60, 30),
]
WINDOWS = [
    (36, 308), (62, 328), (94, 300), (94, 314),
    (386, 334), (417, 288), (417, 302), (424, 316), (446, 322), (479, 304),
]
MASTS = (
    "M97 282 V264 M421 274 V250 M484 290 V276 "
    "M146 352 L152 306 L158 352 M152 306 V292 L132 304 L190 288 M178 291 V316"
)


def each(template: str, rows: list) -> str:
    """Une balise par ligne de table."""
    return "\n".join("      " + template.format(*row) for row in rows)


def edge(side: int, spread: float = 1.0) -> list[str]:
    """Bord de la fissure (-1 gauche, 1 droite), de haut en bas."""
    return [f"{x + side * spread * half:g} {y}" for x, y, half in CRACK]


def polygon(points: list[str]) -> str:
    return "M" + " L".join(points) + " Z"


def gradient(name: str, axis: str, *stops: str) -> str:
    """Dégradé linéaire : axe « x1 y1 x2 y2 », étapes « position couleur »."""
    x1, y1, x2, y2 = axis.split()
    return (
        f'    <linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">\n'
        + each('<stop offset="{}" stop-color="{}"/>', [stop.split() for stop in stops])
        + "\n    </linearGradient>"
    )


def sun_path() -> str:
    """Disque découpé en bandes horizontales."""
    parts = []
    for top, bottom in BANDS:
        a, b = ((SUN_R**2 - (y - SUN_Y) ** 2) ** 0.5 for y in (top, bottom))
        arc = f"A{SUN_R} {SUN_R} 0 0 1"
        parts.append(
            f"M{SUN_X - a:.1f} {top} L{SUN_X + a:.1f} {top} {arc} {SUN_X + b:.1f} {bottom} "
            f"L{SUN_X - b:.1f} {bottom} {arc} {SUN_X - a:.1f} {top} Z"
        )
    return " ".join(parts)


def sun(fill: str) -> str:
    """Les deux moitiés du soleil, décalées de part et d'autre de la fissure."""
    return f"""    <g clip-path="url(#sky)" fill="{fill}">
      <g transform="translate(-5 9)"><path d="{sun_path()}" clip-path="url(#left)"/></g>
      <g transform="translate(5 -9)"><path d="{sun_path()}" clip-path="url(#right)"/></g>
    </g>"""


WATER = each(
    '<rect x="{}" y="{}" width="{}" height="{}" rx="{}"/>',
    [(SUN_X - half, y, 2 * half, h, h / 2) for y, half, h in RIPPLES],
)
BOLT = polygon(edge(-1, 0.45) + edge(1, 0.45)[::-1])
# Lumière de Rémanence : cœur blanc, frange cyan à gauche et magenta à droite.
LIGHT = f"""      <path d="{BOLT}" fill="#25c9f0" transform="translate(-7 0)"/>
      <path d="{BOLT}" fill="#f0358f" transform="translate(7 0)"/>
      <path d="{BOLT}" fill="#ffffff"/>"""

DEFS = f"""  <defs>
{gradient("night", f"0 -60 0 {HORIZON}", "0 #0b0a1c", "0.45 #1b1b3d", "0.8 #3a1a68", "1 #7a1f70")}
{gradient("sea", f"0 {HORIZON} 0 520", "0 #2b1552", "0.5 #14122e", "1 #0b0a1c")}
{gradient("sun", f"0 {SUN_Y - SUN_R} 0 {HORIZON}", *SUN_STOPS)}
{gradient("reflection", f"0 {HORIZON} 0 456", "0 #ff6a7c", "1 #8660ff")}
{gradient("horizon", "-40 0 552 0", "0 #25c9f0", "0.3 #8ff0ff", "0.5 #ffffff", "0.7 #ff8cc0", "1 #f0358f")}
    <radialGradient id="halo" cx="50%" cy="50%" r="50%">
      <stop offset="0.5" stop-color="#ff5a8a" stop-opacity="0.55"/>
      <stop offset="0.75" stop-color="#f0358f" stop-opacity="0.18"/>
      <stop offset="1" stop-color="#8660ff" stop-opacity="0"/>
    </radialGradient>
    <filter id="glow" filterUnits="userSpaceOnUse" x="-256" y="-256" width="1024" height="1024">
      <feGaussianBlur stdDeviation="11"/>
    </filter>
    <clipPath id="sky"><rect x="-256" y="-256" width="1024" height="{HORIZON + 256}"/></clipPath>
    <clipPath id="left"><path d="{polygon(["-256 -256", *edge(-1), "-256 768"])}"/></clipPath>
    <clipPath id="right"><path d="{polygon(["768 -256", *edge(1), "768 768"])}"/></clipPath>
    <clipPath id="water">
{WATER}
    </clipPath>
    <clipPath id="frame"><rect width="{CANVAS}" height="{CANVAS}" rx="112"/></clipPath>
  </defs>"""

# Fond : ciel de nuit, halo, étoiles et mer — seul calque de l'arrière-plan adaptatif.
BG = f"""    <rect x="-256" y="-256" width="1024" height="1024" fill="url(#night)"/>
    <circle cx="{SUN_X}" cy="{SUN_Y}" r="290" fill="url(#halo)"/>
    <g fill="#e4fdff" opacity="0.7">
{each('<circle cx="{}" cy="{}" r="{}"/>', STARS)}
    </g>
    <rect x="-256" y="{HORIZON}" width="1024" height="700" fill="url(#sea)"/>"""

# Premier plan : soleil fendu, fissure, ville, reflets et horizon.
ART = f"""{sun("url(#sun)")}
    <g clip-path="url(#sky)">
      <path d="{BOLT}" fill="#8ff0ff" filter="url(#glow)" opacity="0.75"/>
{LIGHT}
    </g>
    <path d="{MASTS}" fill="none" stroke="#120f2b" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
    <g fill="#120f2b">
{each('<rect x="{}" y="{}" width="{}" height="{}"/>', [(x, HORIZON - h, w, h) for x, w, h in SKYLINE])}
    </g>
    <g fill="#ffd583">
{each('<rect x="{}" y="{}" width="6" height="5"/>', WINDOWS)}
    </g>
    <g fill="url(#reflection)">
{WATER}
    </g>
    <g clip-path="url(#water)"><g transform="translate(0 {HORIZON * (1 + MIRROR):g}) scale(1 -{MIRROR})">
{LIGHT}
    </g></g>
    <g fill="url(#horizon)">
      <rect x="-256" y="{HORIZON - 9}" width="1024" height="18" filter="url(#glow)"/>
      <rect x="-256" y="{HORIZON - 4}" width="1024" height="8"/>
    </g>"""

HEADER = (
    "<!-- Généré par tools/gen_icon.py — ne pas éditer à la main : modifier les "
    "calques du script puis relancer. -->"
)


def svg(body: str) -> str:
    return (
        f"{HEADER}\n<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 {CANVAS} {CANVAS}\" "
        f'width="{CANVAS}" height="{CANVAS}" role="img" aria-label="Aube Fracturée">\n'
        f"{DEFS}\n{body}\n</svg>\n"
    )


def master_svg() -> str:
    """Icône complète : fond + œuvre dans un cartouche arrondi, liseré néon."""
    frame = (
        '    <rect x="5" y="5" width="502" height="502" rx="107" fill="none" '
        'stroke="url(#horizon)" stroke-opacity="0.45" stroke-width="4"/>'
    )
    return svg(f'  <g clip-path="url(#frame)">\n{BG}\n{ART}\n{frame}\n  </g>')


def adaptive_layer(body: str) -> str:
    shift_x = CENTER - ADAPTIVE_SCALE * CENTER
    shift_y = CENTER - ADAPTIVE_SCALE * ADAPTIVE_ANCHOR_Y
    return svg(f'  <g transform="translate({shift_x:.2f} {shift_y:.2f}) scale({ADAPTIVE_SCALE})">\n{body}\n  </g>')


def monochrome_svg() -> str:
    """Silhouette pour les lancements à thème : soleil évidé par la fissure, horizon, reflets.

    Le lancement applique sa propre couleur de premier plan, tout est donc blanc.
    """
    return adaptive_layer(f"""{sun("#ffffff")}
    <g fill="#ffffff">
      <rect x="96" y="{HORIZON - 4}" width="320" height="8" rx="4"/>
{WATER}
    </g>""")


def render_pngs() -> list[Path]:
    """Rasterise les SVG en PNG attendus par l'export Android et le paquet RPM."""
    rsvg = shutil.which("rsvg-convert")
    if rsvg is None:
        print("rsvg-convert absent : SVG écrits, PNG non régénérés.")
        print("Relancer dans le conteneur Fedora : docker run --rm -v \"$PWD:/work\" "
              "-w /work fedora:44 python3 tools/gen_icon.py")
        return []

    targets = [
        (ICON_SVG, ANDROID_DIR / "ic_launcher.png", 192),
        (ANDROID_DIR / "adaptive-foreground.svg", ANDROID_DIR / "ic_launcher_foreground.png", 432),
        (ANDROID_DIR / "adaptive-background.svg", ANDROID_DIR / "ic_launcher_background.png", 432),
        (ANDROID_DIR / "adaptive-monochrome.svg", ANDROID_DIR / "ic_launcher_monochrome.png", 432),
        (ICON_SVG, RPM_DIR / "aube-fracturee.png", 256),
    ]
    written: list[Path] = []
    for source, output, size in targets:
        if not source.exists():
            continue
        subprocess.run([rsvg, "-w", str(size), "-h", str(size), str(source), "-o", str(output)], check=True)
        written.append(output)
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--png-only", action="store_true", help="rasterise sans réécrire les SVG")
    args = parser.parse_args()

    ANDROID_DIR.mkdir(parents=True, exist_ok=True)
    RPM_DIR.mkdir(parents=True, exist_ok=True)

    if not args.png_only:
        files = {
            ICON_SVG: master_svg(),
            ANDROID_DIR / "adaptive-background.svg": adaptive_layer(BG),
            ANDROID_DIR / "adaptive-foreground.svg": adaptive_layer(ART),
            ANDROID_DIR / "adaptive-monochrome.svg": monochrome_svg(),
        }
        for path, text in files.items():
            path.write_text(text, encoding="utf-8")
            print("écrit", path.relative_to(ROOT))

    for path in render_pngs():
        print(f"écrit {path.relative_to(ROOT)} ({path.stat().st_size // 1024} Kio)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
