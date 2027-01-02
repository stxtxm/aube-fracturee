# AGENTS.md — Aube Fracturée

JRPG cyberpunk vu du dessus (≈ 1 h pour l'histoire, ≈ 1 h 30 avec les quêtes annexes), Godot **4.7** / GDScript,
rendu *Compatibilité*, cible Android et Fedora (paquet RPM). L'histoire en trois phrases : depuis neuf ans
il fait nuit, car l'entreprise HELIA a enfermé le soleil en haut de la Tour Phare pour vendre la lumière.
Inès, qui voulait le libérer, y est retenue. Son frère Kael, livreur, doit trouver trois clés pour y monter.
Le jeu est **piloté par les données** : carte, histoire, PNJ, ennemis, objets et boutique sont
des JSON dans `data/`. Le moteur dans `engine/` se contente de les jouer.

## Commandes

| Quoi | Commande |
|---|---|
| Tous les tests (import + unitaires + intégration) | `./test.sh` |
| Une partie des tests | `./test.sh --filter=battle` |
| Lancer le jeu | `./tools/godot --path .` |
| Importer après ajout d'assets | `./tools/godot --headless --path . --import` |
| Régénérer des images (Blender 4.5, voir `docs/ART.md`) | `blender -b --factory-startup -P tools/art/render.py -- people:kael`, puis `python3 tools/art/finish.py people` |
| Régénérer les sons (synthwave, déterministe) | `python3 tools/gen_audio.py [ids…]` |
| Construire le RPM Fedora | `docker run --rm --security-opt label=disable -v "$PWD:/work" -w /work fedora:44 bash packaging/rpm/build-rpm.sh` |

`./test.sh` doit afficher `TESTS: PASS` avant tout commit. La CI exécute la même suite.
Les générateurs demandent `pip install pillow numpy soundfile` ; les images et les sons sont versionnés.

## Carte du dépôt

```
data/                 contenu du jeu (JSON) → docs/CONTENT.md
  game.json           héros, combat, quêtes, départ, ciel, interlocuteurs
  items.json skills.json enemies.json shops.json
  maps/<id>.json      un quartier par carte (tuiles, zones, entités, passages)
  scripts/<id>.json   scripts de mise en scène → docs/SCRIPTING.md
engine/               moteur → docs/ARCHITECTURE.md
  autoload/           singletons : Settings Content Game Controls Audio Screen
  core/               conditions, validateur de contenu, sauvegarde
  world/              carte, acteurs, décors, exploration
  script/             schéma + lecteur de scripts
  battle/             règles (battle_model) et écran (battle_screen)
  ui/                 HUD, dialogues, menus, boutique, titre, commandes tactiles
  game_root.gd        scène principale : relie tout
scripts/              boot + mises à jour in-app (APK/RPM), hors moteur
packaging/rpm/        paquet Fedora : spec, desktop, AppStream, build-rpm.sh
tests/                unit/ integration/ lib/ → docs/TESTING.md
tools/                images 3D (art/, Blender) → docs/ART.md, sons (gen_audio.py), binaire Godot
packaging/android/    icônes du lanceur Android
```

## Règles

1. **Contenu d'abord.** Un PNJ, un dialogue, une quête, un ennemi ou un objet se fait en JSON,
   sans GDScript. Le code ne change que pour ajouter une *capacité* (nouvelle commande, nouveau
   type d'entité…).
2. **Tout est validé au chargement.** `Content` passe `data/` au validateur
   (`engine/core/content_validator.gd`). `test_content` échoue à la moindre erreur. Pour étendre
   un format, ajoute la clé au schéma (`script_schema.gd`, `entity_schema.gd`) **et** sa
   vérification de références dans le validateur.
3. **Typage explicite** quand une valeur vient d'un `Dictionary`, d'un `Variant` ou d'un autoload :
   `var n: int = data.get("n", 0)`. Ce projet traite l'inférence depuis Variant comme une erreur.
   Les nombres JSON sont des `float` : convertis-les avec `int()`.
4. **Entrées = actions.** Ne lis jamais une touche ou un toucher directement. Passe par les actions
   `move_*`, `accept`, `cancel` (maintenu = courir), `menu`. Clavier, manette et commandes tactiles
   les produisent toutes (`engine/autoload/controls.gd`).
5. **Le « juice » passe par les autoloads** : `Screen` (fondus, flash, hit-stop, bandes cinéma,
   bannières, transition en éclats), `Audio` (sons, musique, jingles), `Controls.vibrate()`.
6. **Règles pures, rendu séparé.** Le combat est calculé dans `battle_model.gd` (aucun nœud,
   déterministe avec une graine). L'écran ne fait qu'afficher. Même logique partout où c'est possible.
7. **Sauvegarde versionnée.** Changer le format, c'est incrémenter `FORMAT_VERSION`, écrire la
   migration dans `save_store.gd` et ajouter un test (voir `test_save_store.gd`).
8. **Textes du jeu en français**, ids en `snake_case` ASCII. Une idée par bulle, des mots simples, et
   l'objectif toujours dit en clair : un joueur qui découvre le jeu doit tout comprendre.
9. **Tests.** Une nouvelle règle reçoit un test unitaire, un nouveau parcours un test d'intégration.
   L'équilibrage est vérifié par simulation (`tests/unit/test_balance.gd`) : après une
   modification de stats, relance-le.

## Recettes rapides

- **Nouveau PNJ qui parle** : une entité `npc` dans `data/maps/<quartier>.json` avec
  `"interact": "<script>"`, plus `data/scripts/<script>.json`. Ajoute un interlocuteur dans
  `game.json › speakers` pour avoir nom, portrait et voix.
- **Nouvel ennemi** : une entrée dans `enemies.json` et sa planche de 4 images (`docs/ART.md`), puis ajoute-le à
  la table `encounters` d'une zone ou lance-le avec la commande `battle`.
- **Nouvel objet ou nouvel équipement** : `items.json`, puis `shops.json` pour le vendre (avec un
  `if` pour le débloquer plus tard).
- **Nouvelle étape d'histoire** : un drapeau posé par un script (`set_flag`), une étape dans
  `game.json › quests` avec sa `target` (la flèche y mène, même dans un autre quartier), et des
  entités dont la présence dépend de `if`. Puis `./test.sh --filter=game_flow`.
- **Nouveau quartier** : `data/maps/<id>.json`, ses images (carte, obstacles, décor de combat :
  `docs/ART.md`) et des passages `exit` dans les deux sens.
- **Nouvelle commande de script** : déclare-la dans `ScriptSchema.COMMANDS`, implémente-la dans
  `ScriptRunner._exec()`, documente-la dans `docs/SCRIPTING.md`, puis teste-la dans
  `tests/integration/test_script_runner.gd`.

## Publication

La version est dans `export_presets.cfg` (`version/name`). Pour publier : pousse un tag `vX.Y.Z`.
La CI (`.github/workflows/release.yml`) lance alors les tests, construit l'APK Android, l'export
Linux et le RPM Fedora, puis crée la release GitHub. Le jeu propose ensuite la mise à jour in-app :
APK complet sur Android, RPM complet sur Fedora (téléchargé, vérifié par SHA-256, puis installé
avec `pkexec dnf`). Le PCK reste publié pour les autres bureaux.
