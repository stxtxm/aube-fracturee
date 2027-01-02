# Images

Le jeu reste en 2D, mais toutes ses images sont des rendus 3D faits d'avance : des scripts Python
modèlent personnages, décors et quartiers dans Blender, puis un second script ajoute les halos et
range le résultat dans `assets/`, en WebP. Les images sont versionnées : ni le jeu, ni les tests,
ni la CI n'ont besoin de Blender.

## Régénérer

| Étape | Commande |
|---|---|
| 1. Rendu, dans `build/art/` (hors git) | `blender -b --factory-startup -P tools/art/render.py -- people:kael map:quai` |
| 2. Finition, dans `assets/` | `python3 tools/art/finish.py people maps:quai` |
| 3. Import | `./tools/godot --headless --path . --import` |

Il faut Blender **4.5 LTS** et `pip install pillow numpy`. Le rendu se fait sur le processeur :
un quartier entier est long, mais un rendu interrompu reprend aux morceaux qui manquent dans
`build/art/maps/<id>/` (efface ce dossier pour tout refaire). `SPP=8 ZOOM=25` donne un aperçu
rapide des images de `scenes.py`.

| Fichier de `tools/art/` | Contenu | Travaux de `render.py` | Finition |
|---|---|---|---|
| `kit.py` | matières, formes, lumières, caméra | | |
| `people.py` | personnages et portraits | `people:<id>` `portrait:<id>` | `people` `portraits` `avatar` |
| `fighters.py` | ennemis, Kael au combat | `foe:<id>` `hero:kael` | `enemies` `hero` |
| `props.py` | décors et obstacles | `prop:<id>` `trees:<quartier>` | `props` `trees` |
| `maps.py` | quartiers, construits depuis `data/maps/<id>.json` | `map:<quartier>` | `maps:<quartier>` |
| `scenes.py` | titre, histoire, décors de combat, icône | `scene:<nom>` `battle:<quartier>` | `pictures` `app_icon` |
| `icons.py` | objets | `icons:tout` | `icons` |
| `finish.py` | halos, planches, logo, effets de combat | | `logo` `effects` |

## Style

- **Figurines dans un diorama** : formes rondes, matières propres, petites proportions.
- **Lumière** : nuit bleu marine, éclairage chaud au sol, contours cyan et magenta. L'ambre
  (`#ffb84a`) est réservé à ce qui compte : Lueur, les clés, l'objectif, le soleil.
- **Interface** : panneaux bleu nuit arrondis, texte blanc en Manrope, un seul accent ambre
  (`engine/ui/ui_theme.gd`).

## Formats

La caméra regarde le sol à 45°, sans perspective : une case fait 1 unité de large, et un sol ou un
mur garde à l'écran les proportions de la grille (`kit.py › DEPTH`, `TALL`).

| Image | Format |
|---|---|
| `people/<id>` | images de 160×216. Rangées bas, haut, gauche, droite ; colonnes repos, respiration, clignement, geste, puis la marche (4 ou 8 images) |
| `portraits/<id>` | 3 images de 480×502 : calme, content, inquiet |
| `enemies/<id>` | 4 images carrées : repos A, repos B, attaque, touché ; pieds à 9 % du bas, rien ne doit toucher les bords |
| `hero_battle` | 8 images de 384×384 |
| `props/<id>` | images côte à côte, 96 pixels par case : emprise + 1 case de large, et un quart de case sous le pied |
| `maps/<id>/<x>_<y>` | morceaux de 16 × 16 cases (1536 pixels), avec 6 rangées de plus en haut et en bas |
| `maps/<id>` | plan du quartier, pour le menu |
| `maps/<id>_trees` | obstacles isolés (tuile `tree`), en variantes de 2 × 3 cases |
| `battle/<id>` | décor de combat, 1920×1080 |
| `pictures/<id>` | scène de l'histoire, 1600×1600 : l'essentiel tient au centre, l'écran coupe le reste |
| `icons/<nom>` | objet en `.webp` 160×160, pictogramme d'interface en `.svg` blanc |

Ces tailles sont partagées avec le moteur (`actor.gd`, `prop.gd`, `map_view.gd`,
`battle_screen.gd`) : les changer, c'est changer les deux côtés.

## Recettes

- **Personnage** : une ligne dans `people.py › CAST` (coiffure, tenue, couleurs, accessoires).
- **Décor** : une fonction et une ligne dans `props.py › PROPS` (fonction, nombre d'images, emprise).
- **Ennemi** : une fonction et une ligne dans `fighters.py › FOES`.
- **Quartier** : un thème dans `maps.py › THEMES`, des obstacles dans `props.py › TREES` et un
  décor de combat dans `scenes.py › STAGES`. Après une retouche des tuiles d'une carte, refais son
  rendu : les décors et les personnages sont posés par le moteur, mais sols et murs sont peints.

Une tache noire dans un rendu, ce sont deux faces confondues : écarte l'une des deux formes de 0,01.
