#!/usr/bin/env python3
"""Génère toutes les images du jeu dans assets/ (les sons : gen_audio.py ; les icônes d'application : gen_icon.py)."""

import os

import gen_battle_art
import gen_bosses_art
import gen_characters_art
import gen_enemies_art
import gen_portraits_art
import gen_props_art
import gen_props_indoor_art
import gen_souvenir_art
import gen_tiles_art
import gen_ui_art

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    for module in (gen_tiles_art, gen_souvenir_art, gen_props_art, gen_props_indoor_art, gen_characters_art,
                   gen_portraits_art, gen_enemies_art, gen_bosses_art, gen_battle_art, gen_ui_art):
        module.build_all(ROOT)
        print(module.__name__, "ok")
