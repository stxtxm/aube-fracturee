# Contenu (`data/`)

Tout est validé au chargement par `engine/core/content_validator.gd`. Le test `test_content`
liste chaque erreur avec son emplacement, par exemple
`maps/quai.json entities[3] (orso) : clé inconnue « sprit »`.

Conventions :
- les ids sont en `snake_case` ;
- les cases s'écrivent `[x, y]`, avec l'origine en haut à gauche ;
- les couleurs s'écrivent `"#rrggbb"` ;
- les textes peuvent contenir `{hero}`, `{gold}`, `{level}`, `{item:<id>}` (quantité possédée)
  et `{flag:<nom>}`.

## Conditions (`if`, `done`, `cond`)

Elles servent partout : présence d'une entité, zone de rencontres active, article en vente,
commande de script, option de choix, étapes de quête, ciel.

| Forme | Vraie si… |
|---|---|
| `null` / absent | toujours |
| `true` / `false` | littéral |
| `"drapeau"` / `"!drapeau"` | le drapeau est posé / ne l'est pas |
| `["a", "!b", …]` | toutes les conditions de la liste sont vraies (ET) |
| `{"all": [...]}` / `{"any": [...]}` / `{"not": c}` | ET / OU / NON |
| `{"flag": "n", "gte": 2}` | comparaison numérique sur un drapeau (`eq ne gt gte lt lte` ; un drapeau absent vaut 0) |
| `{"item": "prisme", "gte": 3}` | quantité possédée (par défaut ≥ 1) |
| `{"gold": 50}` / `{"level": 4}` | au moins 50 crédits / au moins le niveau 4 |

Drapeaux posés par le moteur : `chest:<id>` (coffre ouvert) et `trigger:<id>` (déclencheur
`once` déjà joué).

## `game.json`

| Clé | Contenu |
|---|---|
| `title`, `tagline` | Titre et sous-titre de l'écran titre |
| `hero` | `name`, `sprite` (feuille d'exploration), `battle_sprite`, `portrait`, `base` (`max_hp atk def max_ap crit`), `growth` (gain par niveau), `xp_base` + `xp_growth` (XP du niveau n = base + (n−1) × growth), `max_level` |
| `start` | `map`, `cell`, `facing`, `gold`, `items`, `equipment`, `flags`, `script` (lancé sur une nouvelle partie), `rescue` (quartier où reprendre si la carte d'une sauvegarde n'existe plus) |
| `battle` | `start_ap`, `encounter_grace_steps` (pas sans rencontre après un combat), `timing` (fenêtres en secondes), `attack_mult` et `block_mult` (par jugement), `guard_mult`, `crit_mult`, `strong_mult` (technique contre la bonne nature d'ennemi), `flee_chance`, `victory_heal` |
| `dawn` | Ciel de la ville : liste de `{if, tint, gain, weather, sun}`, le premier état vrai gagne. `gain` > 1 éclaircit, `sun` est la couleur du jour qui entre là où il pleuvait. Une carte qui a son propre `tint` l'ignore |
| `quests` | Liste de `{id, name, if, steps: [{id, text, done, target}]}`. La première est la quête principale ; les autres apparaissent quand leur `if` est vrai. L'étape en cours est celle qui suit la dernière dont `done` est vrai : une étape facultative sautée ne retient pas le joueur ; `target` est un id d'entité ou une liste d'ids par ordre de préférence, sur n'importe quelle carte (la flèche traverse les quartiers). Pour une énigme, viser l'indice plutôt que la réponse. Si la cible est dans un quartier encore fermé, le HUD le dit |
| `speakers` | `{id: {name, portrait, pitch}}`, utilisé par `say.who` (nom, portrait, hauteur de la voix) |

## `items.json`

```json
"injecteur": {"name": "Injecteur", "kind": "consumable", "icon": "injecteur", "price": 12, "heal": 35, "desc": "Rend 35 PV."}
```

- `kind` : `consumable`, `weapon`, `armor`, `charm` ou `key`.
- Consommables : `heal`, `cure: "poison"`, `ap`, `battle_only`.
- Équipements : `stats` (`atk def max_hp max_ap crit`) et `tier` (rang, pour savoir ce qui
  améliore l'équipement). Un achat ou un cadeau meilleur que l'équipement porté est équipé d'office.
- Armes : `color`, la couleur du rayon en combat.
- `icon` : un nom parmi `engine/ui/icons.gd › NAMES`.

## `skills.json`

`{name, level (niveau d'apprentissage), ap, power | heal_pct, hits, timed, strong (machine|remanent), effect (stun|poison), chance, cure, vfx, desc}`

## `enemies.json`

```json
"brancard": {"name": "Brancardier automate", "type": "machine", "sprite": "res://assets/enemies/enemy_brancard.png",
             "frames": 4, "scale": 3.0, "level": 7, "hp": 80, "atk": 17, "def": 9, "xp": 40, "gold": 17,
             "drops": [{"item": "injecteur_plus", "chance": 0.15}],
             "moves": [{"name": "Sangles", "power": 1.1, "weight": 3},
                       {"name": "Transfert urgent", "power": 2.1, "telegraph": "Le brancard recule…", "weight": 1}]}
```

- **Nature** (`type`) : `machine` ou `remanent`, obligatoire (voir `skills.json › strong`).
- **Attaques** (`moves`) :
  - `weight` : poids du tirage ;
  - `power` : multiplicateur de dégâts ;
  - `hits` : nombre de coups ;
  - `effect` : `poison`, `stun` ou `drain` sur un coup, ou `guard`, `harden` ou `heal` sans dégâts ;
  - `chance` : probabilité de l'effet ;
  - `telegraph` : texte d'avertissement, le coup part au tour suivant.
- **Boss** : `boss: true` (fuite impossible), `intro`, `tint`, `aura`, et
  `phases: [{hp_below: 0.4, message, moves}]`.
- **Sprite** : bande de 4 images (repos A, repos B, attaque, touché), 80×80 pour un ennemi courant, 128×128 pour un boss. `hover` le fait flotter au-dessus de son ombre (en pixels).
- **Équilibrage** : `tests/unit/test_balance.gd` vérifie qu'un joueur moyen gagne entre 60 et
  97 % des combats contre chaque gardien, au niveau prévu.

## `shops.json`

`{name, speaker, greeting, thanks, items: [{item, price?, if?}]}`. Le `if` sert à débloquer des
articles au fil de l'histoire.

## Cartes (`maps/<id>.json`)

```json
{
  "name": "Les Néons", "tileset": "neons", "music": "neons", "ambience": "city_loop", "weather": "rain",
  "lights": ["#ff4fd0", "#2de2ff"], "motes": "#ff9fe8",
  "spawn": {"cell": [27, 38], "facing": "up"},
  "legend": {".": "grass", ",": "tall", "=": "path", "~": "water", "#": "tree", "H": "wall", "R": "roof"},
  "rows": ["RRRR", "HHHH", ".==.", "…"],
  "zones": [...], "entities": [...]
}
```

- **Quartiers** : `souvenir quai neons metro hopital nef tour`. Le `tileset` donne à la fois les tuiles
  (`assets/tilesets/<tileset>.png`, `<tileset>_trees.png`) et le décor de combat
  (`assets/battle_bg_<tileset>.png`).
- **Ambiance** : `lights` (couleurs des fenêtres allumées), `motes` (particules), `steam` (fumées),
  `butterflies`, `tint` (lumière propre au lieu, sinon le ciel de `game.json › dawn`).
- **Tuiles** (`legend`) : les noms décrivent un rôle, chaque quartier a sa propre image.
  `grass` = sol, `flower` = sol orné, `sand` = second sol, `path` = voie principale (elle mène
  toujours à l'essentiel), `tall` = câbles infestés de parasites où ont lieu les rencontres,
  `water` = eau, rails ou vide, `tree` = mobilier haut, `wall` et `roof` = bâtiments, `door`, `sign`.
  `water tree wall roof sign` sont solides.
- **Zones** : `{id, name, rect: [x, y, l, h], if, encounters: {rate, table: [{enemy, weight, if}]}}`.
  - Le `name` s'affiche en entrant dans la zone.
  - `rate` est la probabilité de rencontre par pas dans les parasites. Elle augmente avec les
    pas sans combat.

### Entités

Clés communes à toutes les entités :

| Clé | Rôle |
|---|---|
| `id` | identifiant |
| `kind` | type d'entité (tableau ci-dessous) |
| `cell` | case d'ancrage : la case en bas à gauche de l'emprise |
| `size` | emprise `[l, h]` |
| `if` | condition de présence |
| `solid` | bloque le passage |
| `interact` | id de script ou liste de commandes |
| `name` | nom de l'entité |
| `prompt` | texte du bouton A |

| `kind` | Clés propres | Par défaut |
|---|---|---|
| `npc` | `sprite` (feuille 8×4 d'images 32×44, comme le héros), `facing`, `wander` (rayon de balade), `portrait`, `pitch` | se tourne vers le héros quand on lui parle |
| `shop` | `shop` (id dans shops.json), `keeper` (feuille du marchand), `sprite` | accueil, boutique, remerciement |
| `stele` | `sprite` | borne d'aube : soigne et sauvegarde |
| `chest` | `item`, `count`, `gold`, `sprite` | s'ouvre une fois (drapeau `chest:<id>`) |
| `exit` | `map`, `to` (case d'arrivée), `dir` (sens de la marche) | chevrons au sol ; y marcher change de carte et sauvegarde |
| `prop` | `sprite`, `frames`, `frame`, `fps`, `loop` (nombre d'images qui bouclent), `glow`, `light`, `states: [{if, frame, glow}]` | décor, examinable s'il a `interact` ; sans `sprite`, point d'intérêt invisible (porte, affiche) |
| `fracture` | `interact` (obligatoire), `sprite`, `frames`, `fps`, `glow`, `light` | fissure animée et lumineuse |
| `sign` | `text`, `sprite` | affiche le texte |
| `trigger` | `touch` (script lancé à l'entrée dans la zone), `once` | invisible |

## Assets

| Type | Format |
|---|---|
| Images | `assets/` (PNG, filtre « nearest ») |
| Décors | `assets/props/` : bandes horizontales d'images de même taille |
| Portraits | `assets/portraits/<id>.png` : 3 × 64×64 (neutre, joyeux, inquiet/surpris/triste). Expressions possibles : `neutral happy worried surprised sad` |
| Sons | `assets/audio/sfx/<id>.wav` |
| Musiques | `assets/audio/music/<id>.ogg`, jouées en boucle |

Le validateur vérifie que chaque son, sprite et portrait cité existe.
