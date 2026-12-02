# Contenu (`data/`)

Tout est validé au chargement par `engine/core/content_validator.gd`. Le test `test_content`
liste chaque erreur avec son emplacement, par exemple
`maps/island.json entities[3] (orso) : clé inconnue « sprit »`.

Conventions :
- les ids sont en `snake_case` ;
- les cases s'écrivent `[x, y]`, avec l'origine en haut à gauche ;
- les couleurs s'écrivent `"#rrggbb"` ;
- les textes peuvent contenir `{hero}`, `{gold}`, `{level}`, `{item:<id>}` (quantité possédée)
  et `{flag:<nom>}`.

## Conditions (`if`, `when`, `done`, `cond`)

Elles servent partout : présence d'une entité, zone de rencontres active, article en vente,
commande de script, option de choix, objectifs.

| Forme | Vraie si… |
|---|---|
| `null` / absent | toujours |
| `true` / `false` | littéral |
| `"drapeau"` / `"!drapeau"` | le drapeau est posé / ne l'est pas |
| `["a", "!b", …]` | toutes les conditions de la liste sont vraies (ET) |
| `{"all": [...]}` / `{"any": [...]}` / `{"not": c}` | ET / OU / NON |
| `{"flag": "n", "gte": 2}` | comparaison numérique sur un drapeau (`eq ne gt gte lt lte` ; un drapeau absent vaut 0) |
| `{"item": "dawn_shard", "gte": 3}` | quantité possédée (par défaut ≥ 1) |
| `{"gold": 50}` / `{"level": 4}` | au moins 50 pièces d'or / au moins le niveau 4 |

Drapeaux posés par le moteur : `chest:<id>` (coffre ouvert) et `trigger:<id>` (déclencheur
`once` déjà joué).

## `game.json`

| Clé | Contenu |
|---|---|
| `title`, `chapter` | Titre et sous-titre de l'écran titre |
| `hero` | `name`, `sprite` (feuille d'exploration), `battle_sprite`, `portrait`, `base` (`max_hp atk def max_ap crit`), `growth` (gain par niveau), `xp_base` + `xp_growth` (XP du niveau n = base + (n−1) × growth), `max_level` |
| `start` | `map`, `cell`, `facing`, `gold`, `items`, `equipment`, `flags`, `script` (lancé sur une nouvelle partie) |
| `battle` | `start_ap`, `encounter_grace_steps` (pas sans rencontre après un combat), `timing` (fenêtres en secondes), `attack_mult` et `block_mult` (par jugement), `guard_mult`, `crit_mult`, `flee_chance`, `victory_heal` |
| `dawn` | `item` dont la quantité choisit la teinte, `tints` (de la nuit à l'aube), `final_flag` (aube complète) |
| `objectives` | Liste ordonnée de `{id, text, when, done, target}`. `target` vaut `[x, y]`, un id d'entité, ou une liste d'ids (la première encore présente sur la carte) |
| `speakers` | `{id: {name, portrait, pitch}}`, utilisé par `say.who` (nom, portrait, hauteur de la voix) |

## `items.json`

```json
"tonic": {"name": "Tonique", "kind": "consumable", "icon": "potion", "price": 12, "heal": 35, "desc": "Rend 35 PV."}
```

- `kind` : `consumable`, `weapon`, `armor`, `charm` ou `key`.
- Consommables : `heal`, `cure: "poison"`, `ap`, `battle_only`.
- Équipements : `stats` (`atk def max_hp max_ap crit`). Un achat qui améliore l'équipement
  actuel est équipé d'office.
- `icon` : un nom parmi `engine/ui/icons.gd › NAMES` (potion, potion_big, antidote, vial, sword,
  sword2, armor, armor2, charm, shard, coin, heart, star, attack, shield, run, bag, scroll, gear,
  person).

## `skills.json`

`{name, level (niveau d'apprentissage), ap, power | heal_pct, timed, effect (stun|poison), chance, cure, vfx, desc}`

## `enemies.json`

```json
"loup": {"name": "Loup cendré", "sprite": "res://assets/enemies/enemy_loup.png", "frames": 4, "scale": 3.0,
         "level": 4, "hp": 46, "atk": 13, "def": 4, "xp": 26, "gold": 11,
         "drops": [{"item": "tonic", "chance": 0.2}],
         "moves": [{"name": "Morsure", "power": 1.0, "weight": 3},
                   {"name": "Bond féroce", "power": 2.0, "telegraph": "Le loup se ramasse…", "weight": 1}]}
```

- **Attaques** (`moves`) :
  - `weight` : poids du tirage ;
  - `power` : multiplicateur de dégâts ;
  - `hits` : nombre de coups ;
  - `effect` : `poison`, `stun` ou `drain` sur un coup, ou `guard`, `harden` ou `heal` sans dégâts ;
  - `chance` : probabilité de l'effet ;
  - `telegraph` : texte d'avertissement, le coup part au tour suivant.
- **Boss** : `boss: true` (fuite impossible), `intro`, `tint`, `aura`, et
  `phases: [{hp_below: 0.4, message, moves}]`.
- **Sprite** : 4 images de 128×128 (repos A, repos B, attaque, touché). `fallback_sprite` sert
  si l'image manque.
- **Équilibrage** : `tests/unit/test_balance.gd` vérifie qu'un joueur moyen gagne entre 60 et
  97 % des combats contre chaque gardien, au niveau prévu.

## `shops.json`

`{name, keeper, portrait, speaker, greeting, thanks, items: [{item, price?, if?}]}`. Le `if` sert
à débloquer des articles au fil de l'histoire.

## Cartes (`maps/<id>.json`)

```json
{
  "name": "Île de l'Aube", "music": "island", "ambience": "waves_loop", "weather": "none",
  "battle_bg": "meadow", "spawn": {"cell": [3, 9], "facing": "right"},
  "legend": {".": "grass", ",": "tall", "~": "water", "T": "tree"},
  "rows": ["~~~~", "~..T", "…"],
  "zones": [...], "entities": [...]
}
```

- **Tuiles** (`legend`) : `grass tall path water tree flower wall roof door sign sand`. Les
  tuiles `water tree wall roof sign` sont solides. Les hautes herbes (`tall`) déclenchent les rencontres.
- **Zones** : `{id, name, rect: [x, y, l, h], if, battle_bg, encounters: {rate, table: [{enemy, weight, if}]}}`.
  - Le `name` s'affiche en entrant dans la zone.
  - `rate` est la probabilité de rencontre par pas dans les hautes herbes. Elle augmente avec les
    pas sans combat.
  - `battle_bg` : `meadow`, `forest`, `shore` ou `lighthouse`.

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
| `stele` | `sprite` | soigne puis propose de sauvegarder |
| `chest` | `item`, `count`, `gold`, `sprite` | s'ouvre une fois (drapeau `chest:<id>`) |
| `prop` | `sprite`, `frames`, `frame`, `fps`, `glow`, `light`, `states: [{if, frame, glow}]` | décor, examinable s'il a `interact` |
| `fracture` | `interact` (obligatoire), `sprite`, `frames`, `fps`, `glow`, `light` | fissure animée et lumineuse |
| `sign` | `text` | affiche le texte |
| `trigger` | `touch` (script lancé à l'entrée dans la zone), `once` | invisible |

## Assets

| Type | Format |
|---|---|
| Images | `assets/` (PNG, filtre « nearest ») |
| Décors | `assets/props/` : bandes horizontales d'images de même taille |
| Portraits | `assets/portraits/<id>.png` : 3 × 64×64 (neutre, joyeux, inquiet/surpris/triste). Expressions possibles : `neutral happy worried surprised sad` |
| Sons | `assets/audio/sfx/<id>.wav` |
| Musiques | `assets/audio/music/<id>.wav`, jouées en boucle |

Le validateur vérifie que chaque son, sprite et portrait cité existe.
