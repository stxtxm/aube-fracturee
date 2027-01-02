# Architecture

## Vue d'ensemble

```
Boot.tscn (scripts/boot.gd, mises à jour)  →  Main.tscn (engine/game_root.gd)
                                                   │
         ┌──────────────┬──────────────┬───────────┼────────────┬──────────────┐
       World           Hud        DialogueBox   ScriptRunner   BattleScreen   PauseMenu / ShopPanel /
   (carte, héros,   (PV, XP, or,   (bulles,      (joue les     (créé à la     TitleScreen /
    entités, trajet, quête suivie,  choix)        scripts)      demande)      TouchControls
    caméra)          flèche)
```

`game_root.gd` construit tout par code (aucune scène à éditer), relie les signaux et sert
d'**hôte** au lecteur de scripts. Cet hôte expose `world`, `dialogue`, `start_battle()`,
`open_shop()`, `travel()` et `entity_commands()`.

## Autoloads (ordre de chargement)

| Nom | Fichier | Rôle |
|---|---|---|
| `UpdateBootstrap` | `scripts/update_bootstrap.gd` | Mises à jour in-app (APK/PCK/RPM) |
| `Settings` | `engine/autoload/settings.gd` | Réglages persistants (`user://settings.cfg`) : volumes, vibrations, aide au timing, mode tactile. Signal `changed(key)` |
| `Content` | `engine/autoload/content.gd` | Charge et valide `data/`. Expose `config items skills enemies shops maps scripts errors`, ainsi que `item(id)`, `enemy(id)`, `script_commands(id)` |
| `Game` | `engine/autoload/game.gd` | État de la partie : niveau, XP, PV, crédits, objets, équipement, drapeaux, carte et position. Gère aussi les quêtes (`quests`, `tracked_quest`, `quest_step`), les conditions (`check`), le texte formaté (`format_text`), l'équipement automatique (`acquire`) et la sauvegarde. Signaux `changed(what)`, `flag_changed`, `notified` |
| `Controls` | `engine/autoload/controls.gd` | Déclare les actions d'entrée, détecte l'appareil (clavier/manette/tactile), fournit `move_vector()` et `vibrate()` |
| `Audio` | `engine/autoload/audio.gd` | Bus Music/SFX, 10 voix SFX, fondu enchaîné de la musique, ambiance, `jingle()` (baisse la musique) |
| `Screen` | `engine/autoload/screen.gd` | Taille logique de l'interface selon l'écran, et effets plein écran : `fade`, `flash`, `letterbox`, `banner`, `hit_stop`, `shatter` (transition de combat) |

## Flux de jeu

1. **Titre.** Choix entre « Continuer » (résumé de la sauvegarde), « Nouvelle partie » (double
   appui si une sauvegarde existe), Options et Mises à jour.
2. **`_enter_world()`.** Charge la carte (`World.load_map`), affiche le HUD et, sur une nouvelle
   partie, lance `game.json › start.script` (le prologue). `travel()` change de carte : fondu,
   chargement, sauvegarde automatique.
3. **Exploration.** `World` lit les actions, déplace le héros case par case (appui bref = se
   tourner, maintien = marcher, B maintenu = courir) et émet ses signaux :
   - `interact_requested(entity)` → `game_root` exécute `entity_commands(entity)`
     (le script de l'entité, sinon un comportement par défaut selon son type) ;
   - `trigger_entered(entity)` → script `touch`, ou `travel()` vers la carte voisine si
     l'entité est un passage (`exit`) ;
   - `encounter(zone)` → tirage dans la table de la zone, puis commande `battle`.
4. **Scripts.** `ScriptRunner.run(commands, {"self": id})` est awaitable. Tant que `runner.busy`
   est vrai, le monde ne répond plus au joueur et les commandes tactiles sont masquées.
5. **Combat.** `game_root.start_battle()` joue la transition (émote, hit-stop, éclats), crée un
   `BattleScreen`, attend `win`/`lose`/`flee`, puis rend la main. Une défaite sans bloc `on_lose`
   recharge la dernière sauvegarde, ou à défaut renvoie à l'entrée du quartier, PV pleins.
6. **Quêtes.** Le HUD affiche l'étape en cours de la quête suivie (celle qui suit la dernière
   accomplie). La quête suivie se choisit dans le Journal ; par défaut, c'est la quête principale.
   Une flèche dorée mène à la `target` de l'étape (voir « Guidage »).

## Monde (`engine/world/`)

- `map_view.gd` : affiche le quartier, une grande image peinte d'avance (voir [ART.md](ART.md)) et
  découpée en morceaux. Seuls ceux qui entourent la caméra sont en mémoire : ils se chargent en
  tâche de fond avant d'apparaître. S'y ajoutent l'eau qui ondule, les obstacles isolés (triés avec
  les personnages) et les poussières lumineuses. Les tuiles (`MapView.TILE_NAMES`) ne servent plus
  qu'aux règles : collisions, rencontres, plan.
- `world.gd` : charge une carte JSON, crée les entités (`Actor` pour les PNJ, `Prop` pour le reste),
  gère les collisions, les invites (« Parler », « Ouvrir »…), les zones, les rencontres, la caméra,
  la teinte du ciel et la météo. `refresh_entities()` s'exécute à chaque `Game.changed` : les
  entités apparaissent ou disparaissent selon leur `if`, et leurs `states` changent d'image ou de lueur.
- `actor.gd` : personnage animé (planche décrite dans [ART.md](ART.md)). Méthodes : marche
  (awaitable), émotes, saut, poses, flash.
- `prop.gd` : décor ancré en bas au centre, avec lueur additive pulsée ; un gardien y reprend sa
  planche de combat.
- `guide.gd` : Lueur, la petite lumière qui vole devant le héros sur le chemin de l'objectif.

### Guidage

Le joueur ne doit jamais se demander où aller :
- `World.guide_cell(target)` donne la case à rejoindre : la première cible présente sur la carte,
  sinon la sortie qui mène à celle où elle se trouve (parcours en largeur des passages ouverts).
- `World.route_to(case)` calcule le trajet praticable (A*, murs et décors solides compris).
- Lueur (`guide.gd`) vole quelques cases devant le héros sur ce trajet, et l'attend au-dessus de la
  cible. Le HUD en tire la distance, une flèche dorée autour du héros, un repère au-dessus de la
  cible quand elle est à l'écran, et le nom des sorties.
- Au bord d'une carte, la caméra dépasse de ce que couvrent le HUD et les boutons
  (`UI.hud_cover`), et `map_view.gd` y prolonge le décor : rien d'utile ne reste caché dessous.
- L'onglet Carte du menu montre le plan du quartier, la voie principale, les bornes, les
  commerces, les sorties et la cible.
- `tests/integration/test_game_flow.gd` suit cette flèche du prologue aux trois fins : si une
  étape n'a pas de cible atteignable, le test échoue.

## Combat (`engine/battle/`)

- `battle_model.gd` : les règles pures.
  - **Charge** (PA) : +2 sur un tir parfait, +1 sur un bon tir, +1 en garde, +1 sur une parade
    parfaite. Les techniques la dépensent.
  - **Nature** : un ennemi est `machine` ou `ombre` ; une technique dont le `strong` y
    correspond frappe plus fort (`game.json › battle.strong_mult`).
  - **Timing** : `judge(écart)` renvoie `perfect`, `good` ou `miss`. Les fenêtres sont dans
    `game.json › battle.timing` et doublent avec l'aide au timing.
  - **Ennemis** : attaques pondérées, attaques télégraphiées (un tour de charge, puis le coup),
    phases de boss (`hp_below`), altérations (poison, étourdissement), drain, carapace, garde.
  - **Simulable** : `tests/unit/test_balance.gd` joue des centaines de combats.
- `battle_screen.gd` : l'affichage et le ressenti. Anneau de timing qui se referme (toucher
  n'importe où compte comme A), chiffres de dégâts, hit-stop, secousses, barre de PV « fantôme »,
  pastilles de Charge, rayon laser à la couleur de l'arme équipée, aura de boss, bulles de tutoriel, écran de résultats animé (XP, or, butin,
  niveaux, techniques apprises). Les sprites s'écrasent ou s'étirent aux impacts et leurs ombres
  au sol suivent les sauts ; un seul écrasement à la fois par sprite, interrompu au redimensionnement.
  Les pieds des personnages sont posés sur l'origine du sprite (calculés depuis les pixels opaques),
  donc l'ombre marque bien le sol. En portrait, le HUD tient en deux bandeaux fins en haut, la scène
  garde le milieu de l'écran et le menu de commandes passe en deux colonnes en bas. En paysage, une
  plaque par coin haut et une barre de commandes tout en bas (cinq sur une rangée, trois pour les
  techniques et les objets). Le menu prend la hauteur de son contenu (`_fit_menu`) et défile au-delà
  de 37 % de l'écran : la scène reste dégagée partout.

## Entrées et commandes tactiles

- Actions : `move_up/down/left/right`, `accept` (A), `cancel` (B, maintenu = courir), `menu`.
- `touch_controls.gd` : joystick **flottant** (il apparaît sous le pouce dans la moitié gauche
  de l'écran et suit le doigt), boutons A et B à droite, bouton menu en haut à droite.
  - Multi-touch : chaque doigt est suivi par son index.
  - On peut glisser de A vers B sans lever le doigt.
  - Les marges d'encoche (zone sûre) sont respectées.
  - Tout est relâché à la perte de focus, à la mise en pause ou quand les commandes sont masquées.
  - Les commandes injectent des `InputEventAction` : le reste du jeu ne voit pas la différence.
- Les commandes tactiles ne sont visibles qu'en exploration. Pendant un dialogue, toucher l'écran
  fait avancer. En combat, toucher n'importe où vaut A.
- Listes (menu, boutique, choix) : le contenu défile au glissement du doigt, même quand le geste
  démarre sur un bouton. Il faut pour cela que tout ce qui est posé dans un `ScrollContainer`
  laisse remonter le toucher (`mouse_filter = PASS`, déjà réglé par `UI.button`). Le focus
  (manette, clavier) fait aussi défiler (`follow_focus`).
- Invite d'interaction (`hud.gd › set_prompt`) : cartouche sur **une seule ligne** au-dessus de la
  cible, avec la touche (`E` au clavier, `A` à la manette). Sans largeur imposée, un `autowrap`
  réduirait le cartouche à un caractère par ligne. Sur mobile, le libellé passe sur le bouton A.
- Bouton « Quitter » : écran titre et onglet Options du menu de pause, sur bureau seulement
  (`UI.shows_quit_button`) ; la fermeture passe par `game_root.gd › _quit_game`. Dans le menu, il
  faut appuyer deux fois (la progression depuis la dernière sauvegarde serait perdue).

## Interface adaptative

- **Taille logique.** `UI.base_size()` choisit la taille logique de la fenêtre d'après son petit
  côté : 540 unités sur un téléphone (densité d'écran prise en compte), jusqu'à 720 sur tablette et
  bureau. `Screen` l'applique à chaque redimensionnement : textes et boutons gardent la même taille
  apparente partout, en portrait comme en paysage.
- **Mises en page.** Chaque écran se redispose dans son `_layout()`, avec deux questions :
  `UI.portrait(taille)` et `UI.compact(taille)` (petit côté < 620). Exemple : les onglets du menu
  sont une colonne de textes sur bureau, une colonne d'icônes sur un téléphone couché et une barre
  d'icônes en haut sur un téléphone debout.
- **Style.** Couleurs, polices, panneaux et boutons viennent de `engine/ui/ui_theme.gd`, et de lui
  seul. Zone sûre (encoche) : `UI.safe_insets()`.

## Sauvegarde

`engine/core/save_store.gd` gère la sauvegarde :
- format JSON versionné (`FORMAT_VERSION = 4`) ;
- écriture atomique (fichier `.tmp` puis renommage) ;
- validation stricte à la lecture ;
- les formats 1 à 3 (jusqu'à la 0.11.0) racontent une autre histoire : la partie n'est pas
  convertie mais rangée à côté (`*_ancienne_v<format>.json`), jamais effacée, et l'écran titre le dit.

La partie est enregistrée aux bornes de soin, à chaque changement de quartier et par la commande
de script `save`.

`Game.to_save()` et `Game.apply_save()` font la conversion. Au chargement, un contenu qui a changé
ne casse pas la partie : un objet inconnu est ignoré, une carte disparue renvoie au quartier
`start.rescue`, et une case devenue un mur renvoie à l'entrée du quartier.

## Ajouter une capacité au moteur

| Besoin | Où |
|---|---|
| Commande de script | `ScriptSchema.COMMANDS` + `ScriptRunner._exec()` + `docs/SCRIPTING.md` + test |
| Type d'entité | `EntitySchema.KINDS` + `World._spawn()` (+ comportement par défaut dans `game_root.entity_commands()`) |
| Clé de condition | `engine/core/conditions.gd` (`check` et `lint`) + `test_conditions.gd` |
| Effet d'attaque ennemie | `battle_model.gd` (`foe_hit`/`foe_buff`) + `ContentValidator.MOVE_EFFECTS` + test |
| Réglage | `Settings.DEFAULTS` + `pause_menu.gd` (onglet Options) |
