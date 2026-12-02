#!/usr/bin/env python3
"""Génère les assets pixel-art du jeu dans res://assets/."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from gen_world_art import build_tileset, build_trees, build_hero_overworld
from gen_battle_art import build_hero_battle, build_enemies, build_vfx_sheet, build_battle_bgs
from gen_characters_art import build_all as build_characters
from gen_props_art import build_all as build_props
from gen_ui_art import build_all as build_ui


def build_new_assets(root: str) -> None:
    """PNJ, portraits, boss, décors, fond du phare et interface : uniquement de nouveaux fichiers."""
    build_characters(root)
    build_props(root)
    build_ui(root)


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
    build_new_assets(ROOT)
    print("Assets générés dans", assets_dir)


if __name__ == "__main__":
    main()
