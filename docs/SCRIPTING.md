# Scripts de mise en scène (`data/scripts/<id>.json`)

Un script est une liste de commandes JSON jouées dans l'ordre par
`engine/script/script_runner.gd`. Toutes les commandes attendent la fin de leur effet
(dialogue lu, déplacement terminé…), sauf si elles ont `"wait": false`.

```json
{"commands": [
  {"cmd": "emote", "actor": "orso", "icon": "exclaim"},
  {"cmd": "say", "who": "orso", "expr": "happy", "text": "Bonjour {hero} !"},
  {"cmd": "give_item", "item": "tonic", "count": 2},
  {"cmd": "set_flag", "flag": "orso_greeted"}
]}
```

**Règles communes :**
- Chaque commande accepte `"if": <condition>` (voir `docs/CONTENT.md`) : la commande est
  ignorée si la condition est fausse.
- Les **acteurs** sont `"player"`, l'`id` d'un PNJ, l'`id` d'un étal (son marchand), ou
  `"self"` (l'entité qui a lancé le script).
- Les **directions** sont `up`, `down`, `left`, `right`. La commande `face` accepte aussi un id
  d'acteur, pour se tourner vers lui.
- Les **textes** acceptent les jetons `{hero}`, `{gold}`, `{level}`, `{item:<id>}` et `{flag:<nom>}`.
- La validation est faite par `ScriptSchema` : une clé inconnue ou manquante est une erreur de contenu.

Un script est lancé quand on interagit avec une entité (`"interact": "<id>"`), quand on entre
dans un déclencheur (`"touch": "<id>"`), au début d'une partie (`game.json › start.script`), ou
par la commande `call`.

## Déroulement

| Commande | Clés | Effet |
|---|---|---|
| `if` | `cond`, `then`, `else` | Branche selon une condition |
| `call` | `script` | Joue un autre script (16 niveaux d'imbrication au plus) |
| `wait` | `time` | Pause (en secondes) |
| `end` | — | Arrête tout le script, y compris les scripts appelants |

## Dialogues et textes

| Commande | Clés | Effet |
|---|---|---|
| `say` | `text`, `who`, `portrait`, `expr`, `pitch` | Bulle de dialogue avec texte qui s'écrit lettre à lettre et voix. `who` est un id de `game.json › speakers` (nom, portrait et voix). `expr` vaut `neutral`, `happy`, `worried`, `surprised` ou `sad`. Sans `who`, c'est une narration |
| `choice` | `options: [{text, if, then}]`, `text`, `who`, `portrait`, `expr` | Choix multiple. B choisit la dernière option |
| `notify` | `text`, `icon` | Notification discrète (toast) |
| `banner` | `title`, `subtitle`, `time` | Grand titre centré (chapitre, éclat obtenu…) |

## Acteurs

| Commande | Clés | Effet |
|---|---|---|
| `move` | `actor`, `to` \| `by` \| `path`, `run`, `wait`, `face` | Marche case par case (trajets en L, sans diagonale). `face` donne la direction finale |
| `face` | `actor`, `dir` | Se tourne vers une direction ou un acteur |
| `emote` | `actor`, `icon`, `wait` | Bulle d'émotion : `exclaim question dots music heart anger sweat sparkle` |
| `jump` | `actor`, `height` | Petit saut |
| `pose` | `actor`, `pose` | `stand`, `lie` (allongé) ou `gesture` (bras levé) |
| `teleport` | `actor`, `to`, `face` | Déplacement instantané (à faire pendant un fondu au noir) |

## Caméra et écran

| Commande | Clés | Effet |
|---|---|---|
| `camera` | `to` \| `actor` \| `follow: true`, `time`, `zoom`, `wait` | Déplace la caméra. `follow` la ramène sur le héros |
| `shake` | `power`, `time` | Secousse |
| `fade` | `to` (0 = visible, 1 = noir), `time`, `color`, `wait` | Fondu |
| `flash` | `color`, `time` | Éclair plein écran |
| `tint` | `color` \| `dawn: true`, `time` | Teinte du monde. `dawn` revient à la teinte de l'aube correspondant à la progression |
| `letterbox` | `on`, `time` | Bandes cinéma. Le HUD et les commandes tactiles sont masqués |
| `weather` | `type` | `none`, `rain` ou `storm` (pluie, éclairs, tonnerre) |

## Audio

| Commande | Clés | Effet |
|---|---|---|
| `music` | `id` (`null` = arrêt), `fade` | Musique (`assets/audio/music/<id>.wav`) |
| `sfx` | `id`, `pitch`, `volume` | Bruitage (`assets/audio/sfx/<id>.wav`) |
| `ambience` | `id` | Boucle d'ambiance (vagues, pluie) |

## État de la partie

| Commande | Clés | Effet |
|---|---|---|
| `set_flag` | `flag`, `value` (par défaut `true`), `add` | Pose un drapeau. `add` incrémente un compteur, `value: false` efface le drapeau |
| `give_item` / `take_item` | `item`, `count`, `quiet` | Donne ou retire des objets. Sans `quiet`, joue un jingle et affiche une notification |
| `give_gold` / `take_gold` | `amount`, `quiet` | Or |
| `heal` | — | PV au maximum |
| `save` | `ask` | Sauvegarde. Avec `ask`, propose « Sauvegarder / Plus tard » |
| `shop` | `id` | Ouvre une boutique de `shops.json`, puis attend sa fermeture |
| `battle` | `enemy`, `bg`, `music`, `can_flee`, `tutorial`, `on_win`, `on_lose`, `on_flee` | Lance un combat, puis joue le bloc correspondant au résultat. Une défaite **sans** `on_lose` arrête le script et ramène à la dernière sauvegarde. Avec `on_lose`, le héros revient avec 1 PV et le script continue |

## Exemples

**PNJ dont le dialogue suit l'histoire** (la première branche vraie gagne grâce à `end`) :

```json
{"commands": [
  {"cmd": "if", "cond": "dawn_restored", "then": [
    {"cmd": "say", "who": "orso", "expr": "happy", "text": "Regarde-moi ce soleil !"}, {"cmd": "end"}]},
  {"cmd": "if", "cond": {"item": "dawn_shard", "gte": 3}, "then": [
    {"cmd": "say", "who": "orso", "text": "Va au phare !"}, {"cmd": "end"}]},
  {"cmd": "say", "who": "orso", "text": "Il reste des fissures à refermer."}
]}
```

**Combat de boss avec récompense** (voir `data/scripts/fracture_prairie.json`) :

```json
{"cmd": "battle", "enemy": "ambrelin", "bg": "meadow", "music": "boss", "on_win": [
  {"cmd": "set_flag", "flag": "fracture_prairie"},
  {"cmd": "give_item", "item": "dawn_shard", "quiet": true},
  {"cmd": "banner", "title": "Éclat d'aube", "subtitle": "{item:dawn_shard} / 3"},
  {"cmd": "save"}
]}
```

**Cinématique** : `letterbox on` → `fade 1` → `teleport`/`camera` → `fade 0` → dialogues →
`letterbox off`. Voir `data/scripts/prologue.json`.

## Ajouter une commande

1. Déclare-la dans `ScriptSchema.COMMANDS` (`req`, `opt`, `blocks`).
2. Implémente-la dans `ScriptRunner._exec()`. Si elle doit laisser la bulle de dialogue ouverte,
   ajoute-la à `KEEPS_DIALOGUE`.
3. Si elle référence du contenu (objet, son, script…), vérifie cette référence dans
   `ContentValidator._check_script()`.
4. Documente-la ici et teste-la dans `tests/integration/test_script_runner.gd`.
