# Architecture

## Vue d'ensemble

```
Boot.tscn (scripts/boot.gd, mises à jour)  →  Main.tscn (engine/game_root.gd)
                                                   │
         ┌──────────────┬──────────────┬───────────┼────────────┬──────────────┐
       World           Hud        DialogueBox   ScriptRunner   BattleScreen   PauseMenu / ShopPanel /
   (carte, héros,   (PV, XP, or,   (bulles,      (joue les     (créé à la     TitleScreen /
    entités,         objectif,      choix)        scripts)      demande)      TouchControls
    caméra)          flèche)
```

`game_root.gd` construit tout par code (aucune scène à éditer), relie les signaux et sert
d'**hôte** au lecteur de scripts. Cet hôte expose `world`, `dialogue`, `start_battle()`,
`open_shop()` et `entity_commands()`.

## Autoloads (ordre de chargement)

| Nom | Fichier | Rôle |
|---|---|---|
| `UpdateBootstrap` | `scripts/update_bootstrap.gd` | Mises à jour in-app (APK/PCK/RPM) |
| `Settings` | `engine/autoload/settings.gd` | Réglages persistants (`user://settings.cfg`) : volumes, vibrations, aide au timing, mode tactile. Signal `changed(key)` |
| `Content` | `engine/autoload/content.gd` | Charge et valide `data/`. Expose `config items skills enemies shops maps scripts errors`, ainsi que `item(id)`, `enemy(id)`, `script_commands(id)` |
| `Game` | `engine/autoload/game.gd` | État de la partie : niveau, XP, PV, or, objets, équipement, drapeaux, position. Gère aussi les conditions (`check`), le texte formaté (`format_text`) et la sauvegarde. Signaux `changed(what)`, `flag_changed`, `notified` |
| `Controls` | `engine/autoload/controls.gd` | Déclare les actions d'entrée, détecte l'appareil (clavier/manette/tactile), fournit `move_vector()` et `vibrate()` |
| `Audio` | `engine/autoload/audio.gd` | Bus Music/SFX, 10 voix SFX, fondu enchaîné de la musique, ambiance, `jingle()` (baisse la musique) |
| `Screen` | `engine/autoload/screen.gd` | Effets plein écran : `fade`, `flash`, `letterbox`, `banner`, `hit_stop`, `shatter` (transition de combat) |

## Flux de jeu

1. **Titre.** Choix entre « Continuer » (résumé de la sauvegarde), « Nouvelle partie » (double
   appui si une sauvegarde existe), Options et Mises à jour.
2. **`_enter_world()`.** Charge la carte (`World.load_map`), affiche le HUD et, sur une nouvelle
   partie, lance `game.json › start.script` (le prologue).
3. **Exploration.** `World` lit les actions, déplace le héros case par case (appui bref = se
   tourner, maintien = marcher, B maintenu = courir) et émet ses signaux :
   - `interact_requested(entity)` → `game_root` exécute `entity_commands(entity)`
     (le script de l'entité, sinon un comportement par défaut selon son type) ;
   - `trigger_entered(entity)` → script `touch` ;
   - `encounter(zone)` → tirage dans la table de la zone, puis commande `battle`.
4. **Scripts.** `ScriptRunner.run(commands, {"self": id})` est awaitable. Tant que `runner.busy`
   est vrai, le monde ne répond plus au joueur et les commandes tactiles sont masquées.
5. **Combat.** `game_root.start_battle()` joue la transition (émote, hit-stop, éclats), crée un
   `BattleScreen`, attend `win`/`lose`/`flee`, puis rend la main. Une défaite sans bloc `on_lose`
   recharge la dernière sauvegarde, ou à défaut renvoie au point de départ, PV pleins.
6. **Objectifs.** Le premier objectif de `game.json › objectives` dont `when` est vrai et `done`
   faux s'affiche dans le HUD. Une flèche dorée pointe vers sa `target`.

## Monde (`engine/world/`)

- `map_view.gd` : dessine les tuiles (`MapView.TILE_NAMES`), l'herbe qui bruisse et les lucioles.
- `world.gd` : charge une carte JSON, crée les entités (`Actor` pour les PNJ, `Prop` pour le reste),
  gère les collisions, les invites (« Parler », « Ouvrir »…), les zones, les rencontres, la caméra,
  la teinte de l'aube et la météo. `refresh_entities()` s'exécute à chaque `Game.changed` : les
  entités apparaissent ou disparaissent selon leur `if`, et leurs `states` changent d'image ou de lueur.
- `actor.gd` : personnage animé. Feuille 8×4 d'images 32×44 : lignes bas/haut/gauche/droite ;
  colonnes 0 repos, 1 respiration, 2 clignement, 3 à 6 marche, 7 geste. Méthodes : marche
  (awaitable), émotes, saut, poses, flash.
- `prop.gd` : décor animé, ancré en bas au centre, avec lueur additive pulsée et dissolution.

## Combat (`engine/battle/`)

- `battle_model.gd` : les règles pures.
  - **Élan** (PA) : +2 sur un coup parfait, +1 sur un bon coup, +1 en garde, +1 sur une parade
    parfaite. Les techniques le dépensent.
  - **Timing** : `judge(écart)` renvoie `perfect`, `good` ou `miss`. Les fenêtres sont dans
    `game.json › battle.timing` et doublent avec l'aide au timing.
  - **Ennemis** : attaques pondérées, attaques télégraphiées (un tour de charge, puis le coup),
    phases de boss (`hp_below`), altérations (poison, étourdissement), drain, carapace, garde.
  - **Simulable** : `tests/unit/test_balance.gd` joue des centaines de combats.
- `battle_screen.gd` : l'affichage et le ressenti. Anneau de timing qui se referme (toucher
  n'importe où compte comme A), chiffres de dégâts, hit-stop, secousses, barre de PV « fantôme »,
  pastilles d'Élan, aura de boss, bulles de tutoriel, écran de résultats animé (XP, or, butin,
  niveaux, techniques apprises). Les sprites s'écrasent ou s'étirent aux impacts et leurs ombres
  au sol suivent les sauts ; un seul écrasement à la fois par sprite, interrompu au redimensionnement.
  Les pieds des personnages sont posés sur l'origine du sprite (calculés depuis les pixels opaques),
  donc l'ombre marque bien le sol. En portrait, le HUD tient en deux bandeaux fins en haut, la scène
  garde le milieu de l'écran et le menu de commandes passe en deux colonnes en bas. En paysage, une
  plaque par coin haut, les commandes compactes en bas à gauche et les messages à droite : la scène
  centrale reste entièrement dégagée.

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
- Menu de pause : le contenu défile au glissement du doigt (`pause_menu.gd › _input`), même quand
  le geste démarre sur un bouton, car un `ScrollContainer` ne reçoit pas ces événements. Le focus
  (manette, clavier) fait aussi défiler (`follow_focus`).
- Invite d'interaction (`hud.gd › set_prompt`) : cartouche sur **une seule ligne** au-dessus de la
  cible, avec la touche (`E` au clavier, `A` à la manette). Sans largeur imposée, un `autowrap`
  réduirait le cartouche à un caractère par ligne. Sur mobile, le libellé passe sur le bouton A.
- Bouton « Quitter » : écran titre et onglet Options du menu de pause, sur bureau seulement
  (`UI.shows_quit_button`) ; la fermeture passe par `game_root.gd › _quit_game`. Dans le menu, il
  faut appuyer deux fois (la progression depuis la dernière stèle serait perdue).

## Sauvegarde

`engine/core/save_store.gd` gère la sauvegarde :
- format JSON versionné (`FORMAT_VERSION = 2`) ;
- écriture atomique (fichier `.tmp` puis renommage) ;
- validation stricte à la lecture ;
- migration automatique depuis la v1 (≤ 0.9.7).

`Game.to_save()` et `Game.apply_save()` font la conversion. Les objets et cartes inconnus sont
ignorés au chargement, ce qui évite qu'un contenu supprimé casse une sauvegarde.

## Ajouter une capacité au moteur

| Besoin | Où |
|---|---|
| Commande de script | `ScriptSchema.COMMANDS` + `ScriptRunner._exec()` + `docs/SCRIPTING.md` + test |
| Type d'entité | `EntitySchema.KINDS` + `World._spawn()` (+ comportement par défaut dans `game_root.entity_commands()`) |
| Clé de condition | `engine/core/conditions.gd` (`check` et `lint`) + `test_conditions.gd` |
| Effet d'attaque ennemie | `battle_model.gd` (`foe_hit`/`foe_buff`) + `ContentValidator.MOVE_EFFECTS` + test |
| Réglage | `Settings.DEFAULTS` + `pause_menu.gd` (onglet Options) |
