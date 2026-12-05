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
# largeur) : on agrandit l'œuvre autour du soleil et de l'éclat, la queue de la
# faille étant volontairement coupée par le masque du lancement.
ADAPTIVE_SCALE = 0.70
ADAPTIVE_ANCHOR_Y = 264.0  # centre visuel de l'œuvre, ramené au centre du canvas

SUN_X, SUN_Y, SUN_R = 256.0, 238.0, 132.0
RIFT = (
    "M356 46 L322 138 L344 176 L300 252 L320 296 L278 370 "
    "L296 414 L250 478 L228 474 L214 412 L254 344 L236 300 "
    "L278 226 L258 188 L300 136 L334 44 Z"
)
SHARD_OUTLINE = "M256 312 L302 392 L282 450 L256 488 L230 450 L210 392 Z"
SPARKS = (
    '<path d="M132 330 L144 356 L132 380 L120 356 Z"/>\n'
    '      <path d="M392 300 L401 319 L392 338 L383 319 Z" opacity="0.7"/>'
)

DEFS = f"""  <defs>
    <radialGradient id="bg" cx="50%" cy="36%" r="80%">
      <stop offset="0" stop-color="#263d63"/>
      <stop offset="0.46" stop-color="#111d34"/>
      <stop offset="1" stop-color="#05080e"/>
    </radialGradient>
    <radialGradient id="halo" cx="50%" cy="50%" r="50%">
      <stop offset="0" stop-color="#ffd98a" stop-opacity="0.62"/>
      <stop offset="0.5" stop-color="#f0b45a" stop-opacity="0.2"/>
      <stop offset="1" stop-color="#f0b45a" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="sun" cx="42%" cy="34%" r="68%">
      <stop offset="0" stop-color="#fff9e8"/>
      <stop offset="0.34" stop-color="#ffe7aa"/>
      <stop offset="0.7" stop-color="#f3c46b"/>
      <stop offset="1" stop-color="#bd7627"/>
    </radialGradient>
    <linearGradient id="rift" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#ddfffb"/>
      <stop offset="0.32" stop-color="#82f2e9"/>
      <stop offset="0.72" stop-color="#25adb2"/>
      <stop offset="1" stop-color="#084b59"/>
    </linearGradient>
    <linearGradient id="shard" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#eafffd"/>
      <stop offset="0.38" stop-color="#84eee7"/>
      <stop offset="0.74" stop-color="#2cb9b8"/>
      <stop offset="1" stop-color="#0a626e"/>
    </linearGradient>
    <linearGradient id="shardDark" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#126f7a"/>
      <stop offset="1" stop-color="#052b38"/>
    </linearGradient>
    <filter id="glow" x="-70%" y="-70%" width="240%" height="240%">
      <feGaussianBlur stdDeviation="13"/>
    </filter>
    <mask id="sunMask">
      <rect width="{CANVAS}" height="{CANVAS}" fill="#ffffff"/>
      <path d="{RIFT}" fill="#000000"/>
    </mask>
    <clipPath id="frame"><rect width="{CANVAS}" height="{CANVAS}" rx="112"/></clipPath>
  </defs>"""

# Fond : ciel nocturne, étoiles et halo — seule couche du arrière-plan adaptatif.
BG = f"""    <rect width="{CANVAS}" height="{CANVAS}" fill="url(#bg)"/>
    <g fill="#dce9ff">
      <circle cx="78" cy="96" r="2.2" opacity="0.5"/>
      <circle cx="424" cy="72" r="1.7" opacity="0.42"/>
      <circle cx="112" cy="184" r="1.4" opacity="0.34"/>
      <circle cx="398" cy="164" r="2" opacity="0.4"/>
      <circle cx="62" cy="268" r="1.3" opacity="0.3"/>
      <circle cx="454" cy="250" r="1.6" opacity="0.32"/>
    </g>
    <circle cx="{CENTER}" cy="238" r="206" fill="url(#halo)"/>"""

# Premier plan : soleil fracturé, faille, éclat de cristal et étincelles.
ART = f"""    <g stroke="#f3cd86" stroke-opacity="0.5" stroke-width="5" stroke-linecap="round">
      <line x1="256" y1="54" x2="256" y2="94"/>
      <line x1="256" y1="54" x2="256" y2="94" transform="rotate(30 256 238)"/>
      <line x1="256" y1="54" x2="256" y2="94" transform="rotate(60 256 238)"/>
      <line x1="256" y1="54" x2="256" y2="94" transform="rotate(90 256 238)"/>
      <line x1="256" y1="54" x2="256" y2="94" transform="rotate(120 256 238)"/>
      <line x1="256" y1="54" x2="256" y2="94" transform="rotate(150 256 238)"/>
      <line x1="256" y1="54" x2="256" y2="94" transform="rotate(180 256 238)"/>
      <line x1="256" y1="54" x2="256" y2="94" transform="rotate(210 256 238)"/>
      <line x1="256" y1="54" x2="256" y2="94" transform="rotate(240 256 238)"/>
      <line x1="256" y1="54" x2="256" y2="94" transform="rotate(270 256 238)"/>
      <line x1="256" y1="54" x2="256" y2="94" transform="rotate(300 256 238)"/>
      <line x1="256" y1="54" x2="256" y2="94" transform="rotate(330 256 238)"/>
    </g>
    <path d="{RIFT}" fill="url(#rift)" filter="url(#glow)" opacity="0.75"/>
    <path d="{RIFT}" fill="url(#rift)"/>
    <g mask="url(#sunMask)">
      <circle cx="{SUN_X}" cy="{SUN_Y}" r="{SUN_R}" fill="url(#sun)"/>
      <circle cx="{SUN_X}" cy="{SUN_Y}" r="131" fill="none" stroke="#ffe7b0" stroke-opacity="0.6" stroke-width="2.5"/>
    </g>
    <path d="{SHARD_OUTLINE}" fill="#4fe0d8" filter="url(#glow)" opacity="0.6"/>
    <g>
      <path d="M256 312 L210 392 L230 450 L256 488 Z" fill="url(#shardDark)" opacity="0.92"/>
      <path d="M256 312 L302 392 L282 450 L256 488 Z" fill="url(#shard)"/>
      <path d="M256 312 L302 392 L256 408 L210 392 Z" fill="#c9fffb" opacity="0.7"/>
      <path d="{SHARD_OUTLINE}" fill="none" stroke="#d8fffb" stroke-opacity="0.8" stroke-width="1.6"/>
      <path d="M256 322 L256 478" stroke="#f2fffe" stroke-opacity="0.85" stroke-width="2.4"/>
      <path d="M210 392 L256 408 L302 392" fill="none" stroke="#eafffd" stroke-opacity="0.4" stroke-width="1.4"/>
    </g>
    <g fill="#8ff4ec" opacity="0.7">
      {SPARKS}
    </g>"""

HEADER = (
    "<!-- Généré par tools/gen_icon.py — ne pas éditer à la main : modifier les "
    "calques du script puis relancer. -->"
)


def svg(body: str, extra_defs: str = "") -> str:
    defs = DEFS.replace("</defs>", extra_defs + "  </defs>") if extra_defs else DEFS
    return (
        f"{HEADER}\n<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 {CANVAS} {CANVAS}\" "
        f'width="{CANVAS}" height="{CANVAS}" role="img" aria-label="Aube Fracturée">\n'
        f"{defs}\n{body}\n</svg>\n"
    )


def master_svg() -> str:
    """Icône complète : fond + œuvre dans un cartouche arrondi, liseré doré."""
    frame = (
        '    <rect x="6" y="6" width="500" height="500" rx="106" fill="none" '
        'stroke="#e8c477" stroke-opacity="0.2" stroke-width="3"/>'
    )
    return svg(f'  <g clip-path="url(#frame)">\n{BG}\n{ART}\n{frame}\n  </g>')


def adaptive_transform() -> str:
    shift_x = CENTER - ADAPTIVE_SCALE * CENTER
    shift_y = CENTER - ADAPTIVE_SCALE * ADAPTIVE_ANCHOR_Y
    return f"translate({round(shift_x, 2)} {round(shift_y, 2)}) scale({ADAPTIVE_SCALE})"


def adaptive_layer(body: str, scale: bool) -> str:
    if not scale:
        return svg(body)
    return svg(f'  <g transform="{adaptive_transform()}">\n{body}\n  </g>')


def monochrome_svg() -> str:
    """Silhouette pour les lancements à thème : soleil évidé par la faille + éclat.

    Le lancement applique sa propre couleur de première plane, tout est donc blanc.
    """
    mask = """
    <mask id="monoMask">
      <circle cx="256" cy="238" r="132" fill="#ffffff"/>
      <path d="RIFT" fill="#000000"/>
    </mask>""".replace("RIFT", RIFT)
    body = f"""    <g fill="#ffffff">
      <circle cx="{SUN_X}" cy="{SUN_Y}" r="{SUN_R}" mask="url(#monoMask)"/>
      <path d="{SHARD_OUTLINE}"/>
      {SPARKS.replace('opacity="0.7"', '')}
      <g stroke="#ffffff" stroke-width="5" stroke-linecap="round" fill="none">
        <path d="M256 54 L256 94"/>
        <path d="M256 54 L256 94" transform="rotate(30 256 238)"/>
        <path d="M256 54 L256 94" transform="rotate(60 256 238)"/>
        <path d="M256 54 L256 94" transform="rotate(90 256 238)"/>
        <path d="M256 54 L256 94" transform="rotate(120 256 238)"/>
        <path d="M256 54 L256 94" transform="rotate(150 256 238)"/>
        <path d="M256 54 L256 94" transform="rotate(180 256 238)"/>
        <path d="M256 54 L256 94" transform="rotate(210 256 238)"/>
        <path d="M256 54 L256 94" transform="rotate(240 256 238)"/>
        <path d="M256 54 L256 94" transform="rotate(270 256 238)"/>
        <path d="M256 54 L256 94" transform="rotate(300 256 238)"/>
        <path d="M256 54 L256 94" transform="rotate(330 256 238)"/>
      </g>
    </g>"""
    return svg(body, extra_defs=mask)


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
            ANDROID_DIR / "adaptive-background.svg": adaptive_layer(BG, scale=False),
            ANDROID_DIR / "adaptive-foreground.svg": adaptive_layer(ART, scale=True),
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
