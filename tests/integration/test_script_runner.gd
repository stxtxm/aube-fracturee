extends "res://tests/lib/test_case.gd"
## Lecteur de scripts branché sur la vraie scène racine (mode rapide).

const GameRoot = preload("res://engine/game_root.gd")

var game: GameRoot


func before_each() -> void:
	Engine.time_scale = 6.0
	game = GameRoot.new()
	game.fast = true
	add(game)
	game.dialogue.auto = true
	Game.set_flag("intro_done")
	Game.map_id = "quai"
	Game.cell = Vector2i(24, 17)
	await game._enter_world(false)


func test_dialogue_flags_items_and_branches() -> void:
	var gold := Game.gold
	await game.runner.run([
		{"cmd": "say", "who": "orso", "text": "Bonjour {hero} !"},
		{"cmd": "set_flag", "flag": "compteur", "add": 2},
		{"cmd": "give_item", "item": "injecteur", "count": 2, "quiet": true},
		{"cmd": "give_gold", "amount": 10, "quiet": true},
		{"cmd": "if", "cond": {"flag": "compteur", "gte": 2}, "then": [{"cmd": "set_flag", "flag": "branche_then"}], "else": [{"cmd": "set_flag", "flag": "branche_else"}]},
		{"cmd": "say", "text": "Ignorée", "if": "drapeau_absent"},
	])
	contains(game.dialogue.history, "Bonjour Kael !", "texte formaté et affiché")
	ok(not game.dialogue.history.has("Ignorée"), "commande conditionnelle ignorée")
	eq(Game.flag("compteur"), 2, "add sur un drapeau numérique")
	ok(Game.flag("branche_then") and not Game.flag("branche_else"), "branche « then »")
	eq(Game.gold, gold + 10, "crédits donnés")
	ok(not game.runner.busy, "le lecteur est libéré")


func test_choice_runs_selected_option() -> void:
	game.dialogue.auto_choice = 1
	await game.runner.run([{"cmd": "choice", "text": "?", "options": [
		{"text": "Un", "then": [{"cmd": "set_flag", "flag": "un"}]},
		{"text": "Deux", "then": [{"cmd": "set_flag", "flag": "deux"}]},
	]}])
	ok(Game.flag("deux") and not Game.flag("un"), "seconde option exécutée")


func test_staging_commands() -> void:
	var orso: Node = game.world.actor("orso")
	var start: Vector2i = orso.cell
	await game.runner.run([
		{"cmd": "move", "actor": "orso", "by": [0, 1]},
		{"cmd": "face", "actor": "orso", "dir": "player"},
		{"cmd": "emote", "actor": "orso", "icon": "heart"},
		{"cmd": "teleport", "actor": "player", "to": [22, 12], "face": "up"},
		{"cmd": "camera", "to": [20, 20], "time": 0.1},
		{"cmd": "camera", "follow": true, "time": 0.1},
		{"cmd": "shake", "power": 2, "time": 0.1},
		{"cmd": "tint", "color": "#ff0000", "time": 0.1},
		{"cmd": "weather", "type": "rain"},
		{"cmd": "letterbox", "on": true, "time": 0.05},
		{"cmd": "letterbox", "on": false, "time": 0.05},
	])
	eq(orso.cell, start + Vector2i(0, 1), "Orso s'est déplacé")
	eq(game.world.player.cell, Vector2i(22, 12), "héros téléporté")
	eq(Game.cell, Vector2i(22, 12), "position reportée")
	eq(game.world.player.facing, Vector2i.UP, "orientation imposée")
	ok(not Screen.letterbox_on(), "bandes retirées")


func test_picture_covers_the_world_until_it_is_removed() -> void:
	await game.runner.run([{"cmd": "picture", "id": "intro_1", "time": 0.05}, {"cmd": "say", "text": "Une image"}, {"cmd": "picture", "id": "intro_2", "time": 0.05}])
	ok(Screen.picture_shown(), "l'image reste sous les dialogues")
	await game.runner.run([{"cmd": "picture", "time": 0.05}])
	ok(not Screen.picture_shown(), "sans id, elle s'efface")


func test_call_and_end() -> void:
	Content.scripts["test_sub"] = {"commands": [{"cmd": "set_flag", "flag": "sous_script"}, {"cmd": "end"}, {"cmd": "set_flag", "flag": "apres_end"}]}
	await game.runner.run([{"cmd": "call", "script": "test_sub"}, {"cmd": "set_flag", "flag": "apres_call"}])
	Content.scripts.erase("test_sub")
	ok(Game.flag("sous_script"), "sous-script exécuté")
	ok(not Game.flag("apres_end") and not Game.flag("apres_call"), "end arrête tout le script")


func test_battle_command_branches() -> void:
	var xp := Game.xp
	await game.runner.run([{"cmd": "battle", "enemy": "drone", "on_win": [{"cmd": "set_flag", "flag": "gagne"}]}])
	ok(Game.flag("gagne"), "branche on_win")
	ok(Game.xp > xp or Game.level > 1, "expérience gagnée")
	eq(game.battle, null, "écran de combat libéré")


func test_defeat_without_save_revives_at_map_entrance() -> void:
	Game.set_hp(1)
	Content.enemies["nocturne"]["atk"] = 999
	await game.runner.run([{"cmd": "battle", "enemy": "nocturne"}, {"cmd": "set_flag", "flag": "apres_defaite"}])
	Content.reload()
	ok(not Game.flag("apres_defaite"), "le script s'arrête après une défaite")
	eq(Game.hp, Game.max_hp(), "PV rendus")
	var spawn: Array = Content.maps["quai"]["spawn"]["cell"]
	eq(Game.cell, Vector2i(int(spawn[0]), int(spawn[1])), "retour à l'entrée du quartier")


func test_defeat_with_on_lose_continues_script() -> void:
	Content.enemies["nocturne"]["atk"] = 999
	await game.runner.run([{"cmd": "battle", "enemy": "nocturne", "on_lose": [{"cmd": "set_flag", "flag": "perdu"}]}, {"cmd": "set_flag", "flag": "suite"}])
	Content.reload()
	ok(Game.flag("perdu") and Game.flag("suite"), "bloc on_lose puis suite du script")
	eq(Game.hp, 1, "le héros revient avec 1 PV")


func test_stele_heals_and_saves() -> void:
	Game.set_hp(3)
	var stele: Dictionary = game.world.entity_def("borne_quai")
	await game.runner.run(game.entity_commands(stele))
	eq(Game.hp, Game.max_hp(), "soin")
	ok(Game.has_save(), "sauvegarde proposée et faite")


func test_chest_gives_once() -> void:
	var chest: Dictionary = game.world.entity_def("coffre_quai_1")
	var gold := Game.gold
	await game.runner.run(game.entity_commands(chest))
	eq(Game.gold, gold + int(chest["gold"]), "or du coffre")
	ok(not game.world._can_interact(chest), "coffre vide ensuite")


func test_shop_buys_and_auto_equips_upgrades() -> void:
	Game.add_gold(200)
	game.shop_panel._shop = Content.shops["mira"]
	contains(game.shop_panel.available_items(), "pistolet", "pistolet en vente")
	ok(not game.shop_panel.available_items().has("carabine"), "carabine verrouillée au début")
	var gold := Game.gold
	ok(game.shop_panel.buy("pistolet"), "achat")
	eq(Game.gold, gold - int(Content.item("pistolet")["price"]), "prix payé")
	eq(Game.equipped("weapon"), "pistolet", "amélioration équipée d'office")
	Game.spend_gold(Game.gold)
	ok(not game.shop_panel.buy("injecteur"), "achat refusé sans or")
	Game.add_gold(100)
	ok(game.shop_panel.buy("injecteur") and game.shop_panel._info.text.begins_with("Acheté"), "le refus s'efface après un achat")


func test_android_back_opens_then_closes_the_menu() -> void:
	for expected in [true, false]:
		game.notification(Node.NOTIFICATION_WM_GO_BACK_REQUEST)
		await frames(3)
		eq(game.pause_menu.is_open(), expected, "retour : menu ouvert puis fermé")
	game.dialogue.auto = false
	game.runner.run([{"cmd": "say", "text": "…"}])
	await until(func() -> bool: return game.dialogue._waiting)
	game.notification(Node.NOTIFICATION_WM_GO_BACK_REQUEST)
	await frames(3)
	ok(game.dialogue._waiting, "mais un geste « retour » ne fait pas défiler le dialogue")
