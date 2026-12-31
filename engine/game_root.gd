extends Node
## Scène principale : assemble le monde, l'interface et les systèmes, et
## orchestre écran titre → exploration → scripts → combats → menus.
## C'est aussi l'« hôte » du lecteur de scripts (world, dialogue,
## start_battle(), open_shop(), travel()).

const World = preload("res://engine/world/world.gd")
const Hud = preload("res://engine/ui/hud.gd")
const DialogueBox = preload("res://engine/ui/dialogue_box.gd")
const TouchControls = preload("res://engine/ui/touch_controls.gd")
const PauseMenu = preload("res://engine/ui/pause_menu.gd")
const ShopPanel = preload("res://engine/ui/shop_panel.gd")
const TitleScreen = preload("res://engine/ui/title_screen.gd")
const BattleScreen = preload("res://engine/battle/battle_screen.gd")
const ScriptRunner = preload("res://engine/script/script_runner.gd")
const UpdateController = preload("res://scripts/update_controller.gd")

var world: World
var hud: Hud
var dialogue: DialogueBox
var touch: TouchControls
var pause_menu: PauseMenu
var shop_panel: ShopPanel
var title: TitleScreen
var runner: ScriptRunner
var updates: UpdateController
var battle: BattleScreen
var in_game := false
## Coupe les transitions longues et l'écran titre (tests automatisés).
var fast := false
## Menu demandé : il attend la fin du pas en cours, qui peut encore déclencher un combat ou une scène.
var _menu_wanted := false
## Quêtes déjà annoncées : id → terminée ?
var _quests_seen: Dictionary = {}


func _ready() -> void:
	world = World.new()
	world.name = "World"
	add_child(world)
	hud = Hud.new()
	hud.world = world
	add_child(hud)
	dialogue = DialogueBox.new()
	add_child(dialogue)
	touch = TouchControls.new()
	add_child(touch)
	pause_menu = PauseMenu.new()
	pause_menu.world = world
	add_child(pause_menu)
	shop_panel = ShopPanel.new()
	add_child(shop_panel)
	title = TitleScreen.new()
	add_child(title)
	runner = ScriptRunner.new()
	runner.host = self
	add_child(runner)
	updates = UpdateController.new()
	add_child(updates)
	world.interact_requested.connect(_on_interact)
	world.trigger_entered.connect(_on_trigger)
	world.encounter.connect(_on_encounter)
	world.zone_entered.connect(hud.show_zone)
	world.prompt_changed.connect(func(text: String) -> void:
		hud.set_prompt(text)
		touch.set_action_label(text)
	)
	Game.changed.connect(func(_what: String) -> void: _update_objective())
	# Les personnages déplacés par un script changent les passages libres.
	runner.finished.connect(func() -> void: world.refresh_entities())
	title.continue_pressed.connect(continue_game)
	title.new_game_pressed.connect(new_game)
	title.options_pressed.connect(pause_menu.open.bind(true))
	title.update_pressed.connect(updates.open)
	updates.badge_changed.connect(title.set_update_badge)
	pause_menu.update_requested.connect(updates.open)
	pause_menu.title_requested.connect(show_title)
	pause_menu.quit_requested.connect(_quit_game)
	title.quit_pressed.connect(_quit_game)
	get_tree().set_auto_accept_quit(true)
	if not fast:
		show_title()


func show_title() -> void:
	in_game = false
	hud.hide()
	Screen.fade(0.0, 0.6)
	await title.show_title(updates.version_text())
	updates.on_game_started()  # après le titre : un panneau qui s'ouvre ici doit garder la sélection
	if not Content.errors.is_empty():
		Game.notify("Contenu invalide (%d erreurs) : voir la console." % Content.errors.size(), "gear")


## Fermeture demandée par l'interface (bouton Quitter, sur bureau).
func _quit_game() -> void:
	get_tree().quit()


func new_game() -> void:
	Game.new_game()
	await _enter_world(true)


func continue_game() -> void:
	if not Game.load_game():
		Game.notify("Sauvegarde illisible : nouvelle partie.", "gear")
		Game.new_game()
	await _enter_world(false)


func _enter_world(fresh: bool) -> void:
	await Screen.fade(1.0, 0.0 if fast else 0.45)
	title.hide_title()
	world.load_map(Game.map_id, Game.cell, Game.facing)
	_quests_seen.clear()
	_announce_quests()
	in_game = true
	hud.show()
	hud.refresh(false)
	_update_objective()
	var start_script := str(Content.config.get("start", {}).get("script", ""))
	if fresh and not start_script.is_empty():
		await runner.run_script(start_script)
	else:
		await Screen.fade(0.0, 0.0 if fast else 0.5)


# --- Exploration -------------------------------------------------------------

func is_exploring() -> bool:
	return in_game and battle == null and not _menu_wanted and not runner.busy and not pause_menu.is_open() \
		and not shop_panel.is_open() and not updates.is_open()


func _process(delta: float) -> void:
	if _menu_wanted and not world.is_stepping():
		_menu_wanted = false
		if is_exploring():
			pause_menu.open()
	var exploring := is_exploring()
	world.controllable = exploring
	var show_touch := exploring and Controls.touch_controls_wanted() and not Screen.letterbox_on()
	if touch.visible != show_touch:
		touch.visible = show_touch
	hud.visible = in_game and battle == null and not Screen.letterbox_on()
	if in_game:
		Game.playtime += delta
		if Engine.get_process_frames() % 12 == 0:
			_update_objective()


func _unhandled_input(event: InputEvent) -> void:
	if not is_exploring():
		return
	if event.is_action_pressed("accept"):
		if world.try_interact():
			get_viewport().set_input_as_handled()
	elif event.is_action_pressed("menu"):
		get_viewport().set_input_as_handled()
		_menu_wanted = true


func _notification(what: int) -> void:
	# Bouton « retour » d'Android : ouvre le menu ou ferme ce qui est ouvert.
	if what == NOTIFICATION_WM_GO_BACK_REQUEST:
		var event := InputEventAction.new()
		event.action = "menu" if is_exploring() else "cancel"
		event.pressed = true
		Input.parse_input_event(event)
		event = event.duplicate()
		event.pressed = false
		Input.parse_input_event(event)


func _on_interact(entity: Dictionary) -> void:
	await runner.run(entity_commands(entity), {"self": str(entity.get("id"))})


func _on_trigger(entity: Dictionary) -> void:
	if bool(entity.get("once", false)):
		Game.set_flag("trigger:%s" % entity["id"])
	var script: Variant = entity.get("touch", entity_commands(entity))
	var commands: Array = Content.script_commands(script) if typeof(script) == TYPE_STRING else script
	await runner.run(commands, {"self": str(entity.get("id"))})


func _on_encounter(zone: Dictionary) -> void:
	var enemy := pick_enemy(zone)
	if enemy.is_empty():
		return
	await runner.run([{"cmd": "battle", "enemy": enemy}])


## Tire un ennemi dans la table de rencontres de la zone (poids + conditions).
static func pick_enemy(zone: Dictionary) -> String:
	var table: Array = []
	var total := 0.0
	for entry in zone.get("encounters", {}).get("table", []):
		if Game.check(entry.get("if")):
			table.append(entry)
			total += float(entry.get("weight", 1))
	var roll := randf() * total
	for entry in table:
		roll -= float(entry.get("weight", 1))
		if roll <= 0.0:
			return str(entry["enemy"])
	return str(table[-1]["enemy"]) if not table.is_empty() else ""


## Commandes à exécuter quand on interagit avec une entité (script fourni ou
## comportement par défaut selon son type).
func entity_commands(entity: Dictionary) -> Array:
	var script: Variant = entity.get("interact")
	if typeof(script) == TYPE_STRING:
		return Content.script_commands(script)
	if typeof(script) == TYPE_ARRAY:
		return script
	var id := str(entity.get("id"))
	match str(entity.get("kind")):
		"sign":
			return [{"cmd": "say", "text": str(entity.get("text", ""))}]
		"stele":
			return [
				{"cmd": "sfx", "id": "save"},
				{"cmd": "heal"},
				{"cmd": "say", "text": "La borne bourdonne. Trente secondes d'aube, piratées sur le réseau de HELIA. Ça suffit pour se rappeler qui on est."},
				{"cmd": "save", "ask": true},
			]
		"exit":
			return [
				{"cmd": "travel", "map": entity["map"], "to": entity["to"], "face": entity["dir"]},
				{"cmd": "save"},
			]
		"chest":
			var commands: Array = [{"cmd": "sfx", "id": "chest_open"}, {"cmd": "set_flag", "flag": "chest:%s" % id}, {"cmd": "wait", "time": 0.3}]
			if entity.has("item"):
				commands.append({"cmd": "give_item", "item": entity["item"], "count": int(entity.get("count", 1))})
			if entity.has("gold"):
				commands.append({"cmd": "give_gold", "amount": int(entity["gold"])})
			return commands
		"shop":
			var shop: Dictionary = Content.shops.get(str(entity.get("shop")), {})
			var who := str(shop.get("speaker", shop.get("keeper", "")))
			return [
				{"cmd": "say", "who": who, "expr": "happy", "text": str(shop.get("greeting", "Bienvenue !"))},
				{"cmd": "shop", "id": str(entity["shop"])},
				{"cmd": "say", "who": who, "text": str(shop.get("thanks", "À bientôt !"))},
			]
	return []


# --- Hôte des scripts ------------------------------------------------------

func open_shop(id: String) -> void:
	await shop_panel.open(id)


func travel(map_id: String, to: Vector2i, face: String, with_fade: bool = true) -> void:
	if with_fade:
		await Screen.fade(1.0, 0.0 if fast else 0.3)
	world.load_map(map_id, to, Game.DIRS.get(face, Vector2i.DOWN))
	_update_objective()
	if with_fade:
		hud.show_zone(str(world.map_data.get("name", "")))
		await Screen.fade(0.0, 0.0 if fast else 0.4)


## Combat complet (transition, écran de combat, retour). Renvoie win/lose/flee.
func start_battle(enemy_id: String, opts: Dictionary = {}) -> String:
	if Content.enemy(enemy_id).is_empty():
		push_error("Combat : ennemi inconnu « %s »" % enemy_id)
		return "win"
	if not opts.has("bg"):
		opts = opts.merged({"bg": world.map_data.get("tileset", "")})
	Audio.play_sfx("encounter")
	Controls.vibrate("medium")
	if world.player != null and not fast:
		await world.player.emote("exclaim", 0.45)
	Audio.stop_music(0.2)
	if fast:
		await Screen.fade(1.0, 0.0)
	else:
		Screen.hit_stop(0.12, 0.2)
		await Screen.shatter()
	battle = BattleScreen.new()
	add_child(battle)
	if fast:
		battle.auto_timing = "perfect"
		battle.autopilot = auto_battle_action
	Screen.fade(0.0, 0.0 if fast else 0.3)
	var result: String = await battle.start(enemy_id, opts)
	await Screen.fade(1.0, 0.0 if fast else 0.35)
	battle.queue_free()
	battle = null
	if result == "lose":
		if not opts.has("on_lose"):
			await _defeat()
			return result
		Game.set_hp(1)  # le bloc on_lose du script décide de la suite
	Audio.play_music(str(world.map_data.get("music", "")))
	await Screen.fade(0.0, 0.0 if fast else 0.45)
	return result


## Pilote automatique des combats (mode `fast` des tests) : soin si besoin, garde
## contre une attaque chargée, meilleure technique possible, sinon attaque.
func auto_battle_action(screen: BattleScreen) -> Dictionary:
	var hero: Dictionary = screen.model.hero
	if float(hero["hp"]) / float(hero["max_hp"]) < 0.4:
		for id in Content.items:
			if Content.item(id).has("heal") and screen.model.can_use_item(id, Game.items):
				return {"type": "item", "id": id}
	if not screen.model.foe["charging"].is_empty():
		return {"type": "guard"}
	var skills: Array = hero.get("skills", []).duplicate()
	skills.reverse()
	for id in skills:
		if Content.skill(id).has("power") and screen.model.can_use_skill(id):
			return {"type": "skill", "id": id}
	return {"type": "attack"}


## Défaite : on reprend à la dernière sauvegarde, ou à l'entrée du quartier si aucune.
func _defeat() -> void:
	if Game.has_save() and Game.load_game():
		Game.notify("« Pas encore », dit une voix. Retour à ta dernière sauvegarde.", "heart")
	else:
		var spawn: Array = world.map_data["spawn"]["cell"]
		Game.heal_full()
		Game.cell = Vector2i(int(spawn[0]), int(spawn[1]))
		Game.notify("« Pas encore », dit une voix.", "heart")
	world.load_map(Game.map_id, Game.cell, Game.facing)
	await Screen.fade(0.0, 0.0 if fast else 0.6)


# --- Quêtes ----------------------------------------------------------------------

## Étape à suivre : celle de la quête choisie dans le journal, sinon de la principale.
func current_objective() -> Dictionary:
	return Game.quest_step(Game.tracked_quest())


func _update_objective() -> void:
	if not in_game:
		return
	_announce_quests()
	var step := current_objective()
	var goal: Variant = world.guide_cell(step.get("target"))
	var quest := str(Game.tracked_quest().get("name", ""))
	if goal == null and step.has("target") and not runner.busy:
		quest += " · pas encore accessible"
	hud.set_objective(Game.format_text(str(step.get("text", ""))), goal, quest)


## Prévient quand une quête apparaît ou se termine (en silence au chargement).
func _announce_quests() -> void:
	for finished: bool in [false, true]:
		for quest in Game.quests(finished):
			var id := str(quest["id"])
			if _quests_seen.get(id) == finished:
				continue
			_quests_seen[id] = finished
			if in_game:
				Game.notify(("Quête terminée : %s" if finished else "Nouvelle quête : %s") % quest["name"], "scroll")
