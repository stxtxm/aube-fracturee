"""Rend les images du jeu : blender -b --factory-startup -P tools/art/render.py -- people:kael portrait:mira map:quai …"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import fighters  # noqa: E402
import icons  # noqa: E402
import maps  # noqa: E402
import people  # noqa: E402
import props  # noqa: E402
import scenes  # noqa: E402

KINDS = {"people": people.sheet, "portrait": people.portrait, "foe": fighters.foe, "hero": fighters.hero, "prop": props.prop, "map": maps.bake, "trees": props.trees, "icons": icons.sheet, "scene": scenes.scene, "battle": scenes.battle}

if __name__ == "__main__":
    for job in sys.argv[sys.argv.index("--") + 1:]:
        kind, name = job.split(":")
        start = time.time()
        KINDS[kind](name)
        print("IMAGE %s %.0f s" % (job, time.time() - start), flush=True)
