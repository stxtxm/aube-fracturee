#!/usr/bin/env python3
"""Génère les assets pixel-art du jeu dans res://assets/."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from gen_world_art import build_tileset, build_trees, build_hero_overworld
from gen_battle_art import build_hero_battle, build_enemies, build_vfx_sheet, build_battle_bgs


def main() -> None:
    assets_dir = os.path.join(ROOT, "assets")
    enemies_dir = os.path.join(assets_dir, "enemies")
    os.makedirs(enemies_dir, exist_ok=True)

    build_tileset(os.path.join(assets_dir, "tileset.png"))
    build_trees(os.path.join(assets_dir, "trees.png"))
    build_hero_overworld(os.path.join(assets_dir, "hero_overworld.png"))
    build_hero_battle(os.path.join(assets_dir, "hero_battle.png"))
    build_enemies(enemies_dir)
    build_vfx_sheet(os.path.join(assets_dir, "vfx_sheet.png"))
    build_battle_bgs(assets_dir)
    print("Assets générés dans", assets_dir)


if __name__ == "__main__":
    main()
