extends "res://tests/lib/test_case.gd"
## Parcours complet en accéléré : prologue → tutoriel → fissure → sauvegarde →
## chargement → phare. Vérifie que l'histoire s'enchaîne sans blocage.

const GameRoot = preload("res://engine/game_root.gd")

var game: GameRoot


func before_each() -> void:
	Engine.time_scale = 8.0
	game = GameRoot.new()
	game.fast = true
	add(game)
	game.dialogue.auto = true


func test_prologue_then_tutorial() -> void:
	await game.new_game()
	ok(Game.flag("intro_done"), "prologue terminé")
	ok(not Screen.letterbox_on(), "bandes cinéma retirées")
	ok(not game.runner.busy, "contrôle rendu au joueur")
	ok(game.is_exploring(), "exploration active")
	eq(game.world.player.cell, Vector2i(10, 9), "héros au camp")
	eq(str(game.current_objective().get("id")), "tutorial", "objectif : hautes herbes")
	ok(Game.item_count("tonic") >= 3, "toniques d'Orso reçus")
	# Le héros entre dans les herbes : combat tutoriel (gagné en pilote automatique).
	game.world.player.place(Vector2i(9, 13))
	var event := InputEventAction.new()
	event.action = "move_down"
	event.pressed = true
	Input.parse_input_event(event)
	ok(await until(func() -> bool: return game.runner.busy, 3.0), "le tutoriel se déclenche")
	event = InputEventAction.new()
	event.action = "move_down"
	event.pressed = false
	Input.parse_input_event(event)
	ok(await until(func() -> bool: return Game.flag("first_battle_done") and not game.runner.busy, 20.0), "premier combat gagné")
	eq(str(game.current_objective().get("id")), "shards", "objectif : fissures")
	ok(game.hud.target != null, "flèche de guidage active")


func test_fracture_save_load_and_finale() -> void:
	await game.new_game()
	Game.set_flag("first_battle_done")
	Game.gain_xp(4000)
	for id in ["dawn_blade", "tide_cloak", "sun_charm"]:
		Game.add_item(id)
		Game.equip(id)
	Game.heal_full()
	# Fissure de la prairie : choix 0 = toucher la fissure, victoire, éclat, sauvegarde auto.
	var fracture: Dictionary = game.world.entity_def("fracture_prairie")
	await game.runner.run(game.entity_commands(fracture), {"self": "fracture_prairie"})
	eq(Game.item_count("dawn_shard"), 1, "éclat obtenu")
	ok(Game.flag("fracture_prairie"), "fissure refermée")
	ok(not game.world.nodes.has("fracture_prairie"), "fissure retirée de la carte")
	ok(Game.has_save(), "sauvegarde automatique")
	# Recharger la partie depuis l'écran titre.
	Game.new_game()
	await game.continue_game()
	eq(Game.item_count("dawn_shard"), 1, "éclat rechargé")
	ok(not game.world.nodes.has("fracture_prairie"), "fissure toujours refermée après chargement")
	# Finale au phare avec les trois éclats.
	Game.add_item("dawn_shard", 2)
	Game.set_flag("fracture_foret")
	Game.set_flag("fracture_ruines")
	eq(str(game.current_objective().get("id")), "lighthouse", "objectif : phare")
	game.world.player.place(Vector2i(42, 6))
	game.world.player.face(Vector2i.UP)
	Game.heal_full()
	await game.runner.run(game.entity_commands(game.world.entity_def("lighthouse")), {"self": "lighthouse"})
	ok(Game.flag("dawn_restored"), "l'aube est restaurée")
	eq(game.world.nodes["lighthouse"].fixed_frame, 1, "le phare brille")
	eq(str(game.current_objective().get("id")), "free", "exploration libre")
