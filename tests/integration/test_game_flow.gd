extends "res://tests/lib/test_case.gd"
## Parcours complet en accéléré : un joueur moyen suit la flèche du prologue aux trois
## fins et boucle toutes les quêtes. Vérifie que rien ne bloque, que le trajet indiqué est
## toujours praticable et que les niveaux conseillés s'atteignent en chemin.

const GameRoot = preload("res://engine/game_root.gd")
const DialogueBox = preload("res://engine/ui/dialogue_box.gd")
const Model = preload("res://engine/battle/battle_model.gd")
const Duel = preload("res://tests/lib/duel.gd")

## Question posée → réponse qui fait avancer (la première partout ailleurs).
const ANSWERS := {
	"Quatre chiffres. Derrière la porte, quelqu'un chante.": 1,
	"« Souhaitez-vous ne pas renoncer à votre abonnement ? »": 1,
	"« Vous êtes sur le point de résilier. »": 1,
}


## Le vrai jeu, sauf les combats (résolus sans écran) et les achats.
class Player extends GameRoot:
	var battles := 0
	var defeats: Array = []
	var bosses: Array = []

	func start_battle(enemy_id: String, opts: Dictionary = {}) -> String:
		battles += 1
		var model = Model.from_game(enemy_id, battles)
		var bag := Game.items.duplicate()
		var outcome := Duel.play(model, bag, battles)
		for id: String in Duel.HEALS:
			Game.remove_item(id, Game.item_count(id) - int(bag.get(id, 0)))
		if model.foe["boss"]:
			bosses.append("%s Nv %d %s" % [enemy_id, Game.level, "gagné" if outcome == "win" else "perdu"])
			print("    ", bosses[-1], " ", Game.equipment.values(), " ", Game.gold, " cr, ", battles, " combats")
		if outcome != "win":
			defeats.append("%s (Nv %d)" % [enemy_id, Game.level])
			if not opts.has("on_lose"):
				await _defeat()
			return "lose"
		var rewards: Dictionary = model.rewards()
		Game.set_hp(int(model.hero["hp"]) + int(Content.config["battle"]["victory_heal"]))
		Game.add_gold(int(rewards["gold"]))
		for drop in rewards["drops"]:
			Game.add_item(drop)
		Game.gain_xp(int(rewards["xp"]))
		Game.steps_since_battle = 0
		return "win"

	## Achète la meilleure arme, puis le reste de l'équipement, puis de quoi se soigner.
	func open_shop(id: String) -> void:
		shop_panel._shop = Content.shops[id]
		var stock: Array = shop_panel.available_items()
		stock.reverse()
		for slot: String in Game.SLOTS:
			for item: String in stock:
				if Content.item(item)["kind"] == slot and Game.is_upgrade(item):
					shop_panel.buy(item)
		for item: String in Duel.HEALS:
			while stock.has(item) and Game.item_count(item) < 3 and shop_panel.buy(item):
				pass


class Reader extends DialogueBox:
	var ending := 0

	func choose(labels: Array, text: String = "", speaker: Dictionary = {}) -> int:
		auto_choice = ending if text == "6 h 11." else int(ANSWERS.get(text, 0))
		return await super(labels, text, speaker)


var game: Player


func before_each() -> void:
	tree.root.size = Vector2i(1280, 720)
	seed(6 * 12)
	game = Player.new()
	game.fast = true
	add(game)
	game.dialogue.queue_free()
	game.dialogue = add(Reader.new())
	game.dialogue.auto = true


## Sans un détour : la flèche seule mène au bout, au bon niveau.
func test_arrow_alone_leads_to_the_end() -> void:
	Engine.time_scale = 60.0
	await game.new_game()
	ok(game.is_exploring(), "le prologue rend la main au joueur")
	await _follow("principale")
	ok(Game.flag("fin_eteindre"), "première fin")
	ok(game.defeats.size() <= 6, "un joueur moyen perd rarement : %s" % [game.defeats])


func test_every_quest_and_ending() -> void:
	Engine.time_scale = 60.0
	await game.new_game()
	await _follow("principale", "metro")
	for giver: String in ["achour", "lou", "nocturne"]:
		await _reach(giver, giver, _talked.bind(giver))
	await _follow("principale", "aveu_sahar")
	await _reach("tomas", "tomas", _talked.bind("tomas"))
	for quest: String in ["toujours_la", "derniere_course", "bloc12"]:
		await _follow(quest)
	await _follow("principale", "etape_7")
	for quest: String in ["photon", "dette"]:
		await _follow(quest)
	await _follow("principale")
	ok(Game.flag("fin") and Game.flag("fin_eteindre"), "première fin")
	for i in [1, 2]:
		game.dialogue.ending = i
		await _reach(["soleil", "fissure_soleil"], "refaire le choix", func() -> bool: return Game.flag(["", "fin_rallumer", "fin_souvenir"][i]))
		eq(["fin_eteindre", "fin_rallumer", "fin_souvenir"].filter(func(id: String) -> bool: return Game.flag(id)).size(), 1, "une seule fin à la fois")
		ok(game.is_exploring(), "on se promène encore après la fin")
	eq(Game.quests().map(func(quest: Dictionary) -> String: return quest["id"]), ["principale"], "toutes les quêtes annexes sont bouclées")
	ok(game.defeats.size() <= 5, "un joueur moyen perd rarement : %s" % [game.defeats])


func test_a_quest_followed_too_early_says_so() -> void:
	Engine.time_scale = 60.0
	for flag in ["reveil", "achour_quete"]:
		Game.set_flag(flag)
	Game.map_id = "neons"
	Game.cell = Vector2i(27, 38)
	Game.save_game()
	await game.continue_game()
	Game.set_flag("suivi", "toujours_la")
	ok(game.hud.target == null and game.hud._quest_label.text.contains("pas encore accessible"), "le métro est fermé : pas de flèche, mais on sait pourquoi")
	Game.set_flag("sahar_examen")
	ok(game.hud.target != null and not game.hud._quest_label.text.contains("pas encore"), "la flèche revient avec le passage")


func test_continue_restores_place_and_flags() -> void:
	Engine.time_scale = 60.0
	Game.set_flag("reveil")
	Game.map_id = "neons"
	Game.cell = Vector2i(27, 38)
	Game.save_game()
	Game.new_game()
	await game.continue_game()
	eq(game.world.map_id, "neons", "quartier rechargé")
	eq(game.world.player.cell, Vector2i(27, 38), "à la même place")
	ok(Game.flag("reveil"), "drapeaux rechargés")
	ok(game.hud.target != null, "la flèche sait déjà où aller")
	game.world._stepping = true
	await press("menu")
	ok(not game.pause_menu.is_open(), "au milieu d'un pas, le menu attend : un combat peut encore commencer")
	game.world._stepping = false
	await frames(2)
	ok(game.pause_menu.is_open(), "puis il s'ouvre")


## Suit une quête jusqu'à l'étape `until` (ou jusqu'au bout).
func _follow(quest_id: String, until: String = "") -> void:
	Game.set_flag("suivi", quest_id)
	while str(Game.tracked_quest().get("id")) == quest_id:
		var step: Dictionary = game.current_objective()
		if step["id"] in [until, "libre"]:
			return
		var label := "%s › %s" % [quest_id, step["id"]]
		if step["id"] == "dedale" and not game.world.nodes.has("echo_3"):
			# Tout est ramassé : on arpente les parasites jusqu'au niveau conseillé.
			await _walk(Vector2i(6, 14))
			await _walk(Vector2i(16, 14))
			continue
		if step["id"] == "cierges":  # l'ordre est dans le cantique, pas sur la flèche
			for id: String in ["cierge_voix", "cierge_memoire"]:
				await _reach(id, label, _talked.bind(id))
			step["target"] = "cierge_coeur"
		var parts: Array = game.world.nodes.keys()
		if not await _reach(step.get("target"), label, func() -> bool: return game.current_objective().get("id") != step["id"] or game.world.nodes.keys() != parts):
			return


## Marche vers `target` en suivant la flèche, de quartier en quartier, jusqu'à ce que
## `done` soit vrai.
func _reach(target: Variant, label: String, done: Callable) -> bool:
	_last_talk = ""
	for attempt in 60:
		if done.call():
			return true
		await _prepare()
		var goal: Variant = game.world.guide_cell(target)
		if goal == null or game.world.route_to(goal).is_empty():
			fail("%s : la flèche ne mène nulle part (%s, %s)" % [label, game.world.map_id, game.world.player.cell])
			return false
		await _walk(goal)
	fail("%s : bloqué (%s, %s)" % [label, game.world.map_id, game.world.player.cell])
	return false


var _last_talk := ""


func _talked(id: String) -> bool:
	return _last_talk == id


func _walk(goal: Vector2i) -> void:
	var world: Node = game.world
	for next: Vector2i in world.route_to(goal).slice(1):
		world.player.face(next - world.player.cell)
		if next == goal and world.is_blocked(next):
			var entity: Dictionary = world.entity_at(next)
			if world._can_interact(entity):
				await game._on_interact(entity)
			_last_talk = str(entity["id"])
			return
		world.player.place(next)
		world._after_step()
		if game.runner.busy:
			await until(func() -> bool: return not game.runner.busy, 30.0)
		if world.player.cell != next:
			return  # un passage ou une défaite nous a emmenés ailleurs


## Se soigne et, à court d'injecteurs, passe au distributeur du quartier.
func _prepare() -> void:
	for id: String in ["injecteur", "injecteur_plus", "nano"]:
		while Game.hp < Game.max_hp() * 0.6 and Game.use_item(id)["ok"]:
			pass
	var stock := 0
	for id: String in Duel.HEALS:
		stock += Game.item_count(id)
	if stock == 0 and Game.gold >= 30:
		for id: String in game.world.nodes:
			if id.begins_with("distributeur") and not game.world.route_to(game.world.entity_cell(id)).is_empty():
				await _walk(game.world.entity_cell(id))
				return
