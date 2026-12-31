# Tests

```bash
./test.sh                     # import + toute la suite (≈ 1 min)
./test.sh --filter=battle     # seulement les suites/tests dont le nom contient « battle »
```

Le lanceur `tests/run_tests.gd` découvre les fichiers `test_*.gd` de `tests/unit/` puis de
`tests/integration/`. Il exécute chaque fonction `test_*` et se termine par
`TESTS: PASS (n tests, m vérifications)` (code 0) ou `TESTS: FAIL` (code 1). La CI exécute la même
commande avant de construire l'APK.

**Isolation entre tests.** Avant chaque test, le lanceur :
- remet `Engine.time_scale` à 1 et retire la pause ;
- efface la sauvegarde et les réglages de test (`user://test_save.json`, `user://test_settings.cfg`) ;
- appelle `Game.new_game()`.

Les nœuds créés avec `add()` sont libérés après le test.

## Écrire un test

```gdscript
extends "res://tests/lib/test_case.gd"

func test_injector_heals() -> void:
	Game.set_hp(5)
	ok(Game.use_item("injecteur")["ok"], "injecteur utilisé")
	ok(Game.hp > 5, "PV rendus")
```

| Outil (`tests/lib/test_case.gd`) | Rôle |
|---|---|
| `ok eq ne near between contains fail` | Assertions (`eq` tolère int/float) |
| `before_all before_each after_each after_all` | Préparation et nettoyage |
| `add(node)` | Ajoute un nœud à l'arbre, libéré à la fin du test |
| `await frames(n)` / `await seconds(t)` | Laisse tourner le jeu |
| `await until(func() -> bool: …, timeout)` | Attend une condition, renvoie `false` en cas d'expiration |
| `await press(action, hold)` | Appuie sur une action d'entrée |

## Piloter le jeu

| Crochet | Effet |
|---|---|
| `GameRoot.fast = true` (avant `add()`) | Pas d'écran titre, fondus instantanés, combats en pilote automatique (`auto_battle_action`) avec timing parfait |
| `dialogue.auto = true` | Les répliques passent seules |
| `dialogue.auto_choice = n` | Option choisie dans les choix |
| `dialogue.history` | Toutes les répliques affichées |
| `BattleScreen.auto_timing = "perfect"\|"good"\|"miss"` | Jugement forcé des attaques et des parades |
| `BattleScreen.autopilot = func(screen) -> Dictionary` | Choix d'action : `{"type": "attack"\|"skill"\|"item"\|"guard"\|"flee", "id": …}` |
| `Engine.time_scale = 8.0` | Accélère les tests d'intégration |

Exemple complet : `tests/integration/test_game_flow.gd`. Un joueur moyen (`tests/lib/duel.gd`) y
suit la flèche du prologue à la première fin sans aucun détour, puis boucle toutes les quêtes et
les trois fins. Ce test échoue si la flèche mène à une impasse, si une étape reste bloquée ou si
les niveaux conseillés ne s'atteignent pas en chemin. C'est le premier à lancer après un
changement de carte, de quête ou d'équilibrage : `./test.sh --filter=game_flow`.

## Pièges du mode headless

- `Input.parse_input_event()` met bien à jour l'état des **actions** (`Input.is_action_pressed`,
  `Controls.move_vector()`), une image plus tard. En revanche, il n'appelle **pas** `_input()`
  sur les nœuds.
- Pour simuler un toucher, utilise `get_tree().root.push_input(event, true)`, en coordonnées
  locales : la fenêtre headless fait 0×0, donc sans `true` les positions sont faussées. Voir
  `test_touch_controls.gd`.
- Les sons et les images manquants ne cassent pas le jeu (un avertissement, une seule fois),
  mais `test_content` échoue tant qu'ils sont référencés sans exister.

## Équilibrage

`tests/unit/test_balance.gd` simule des centaines de combats avec un joueur « moyen » :
- en attaque : 30 % de coups parfaits, 45 % de bons coups, 25 % de ratés ;
- en défense : 15 % de parades parfaites et 35 % de coups bloqués.

Le joueur a le niveau et l'équipement prévus à chaque étape (`STAGES`). Chaque gardien doit être
battable sans être trivial. Pour ajuster, modifie `hp` et `atk`
dans `data/enemies.json`, puis lance `./test.sh --filter=balance` : le test affiche le taux de
victoire de chaque gardien.
