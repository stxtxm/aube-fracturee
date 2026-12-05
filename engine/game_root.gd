extends Node
## Scène principale : assemble le monde, l'interface et les systèmes, et
## orchestre écran titre → exploration → scripts → combats → menus.
## C'est aussi l'« hôte » du lecteur de scripts (world, dialogue,
## start_battle(), open_shop()).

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
	title.show_title(updates.version_text())
	Screen.fade(0.0, 0.6)
	updates.on_game_started()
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
	return in_game and battle == null and not runner.busy and not pause_menu.is_open() \
		and not shop_panel.is_open() and not updates.is_open()


func _process(delta: float) -> void:
	var exploring := is_exploring()
	world.controllable = exploring
	var show_touch := exploring and Controls.touch_controls_wanted() and not Screen.letterbox_on()
	if touch.visible != show_touch:
		touch.visible = show_touch
	hud.visible = in_game and battle == null and not Screen.letterbox_on()
	if in_game:
		Game.playtime += delta
		if hud.target != null and world.player != null:
			_update_target()


func _unhandled_input(event: InputEvent) -> void:
	if not is_exploring():
		return
	if event.is_action_pressed("accept"):
		if world.try_interact():
			get_viewport().set_input_as_handled()
	elif event.is_action_pressed("menu"):
		get_viewport().set_input_as_handled()
		pause_menu.open()


func _notification(what: int) -> void:
	# Bouton « retour » d'Android : ouvre le menu au lieu de quitter le jeu.
	if what == NOTIFICATION_WM_GO_BACK_REQUEST and is_exploring():
		pause_menu.open()


func _on_interact(entity: Dictionary) -> void:
	await runner.run(entity_commands(entity), {"self": str(entity.get("id"))})


func _on_trigger(entity: Dictionary) -> void:
	if bool(entity.get("once", false)):
		Game.set_flag("trigger:%s" % entity["id"])
	var script: Variant = entity.get("touch")
	var commands: Array = Content.script_commands(script) if typeof(script) == TYPE_STRING else script
	await runner.run(commands, {"self": str(entity.get("id"))})


func _on_encounter(zone: Dictionary) -> void:
	var enemy := pick_enemy(zone)
	if enemy.is_empty():
		return
	var bg := str(zone.get("battle_bg", world.map_data.get("battle_bg", "meadow")))
	await runner.run([{"cmd": "battle", "enemy": enemy, "bg": bg}])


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
				{"cmd": "say", "text": "La stèle d'aube pulse doucement… Tes forces te reviennent."},
				{"cmd": "save", "ask": true},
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


## Combat complet (transition, écran de combat, retour). Renvoie win/lose/flee.
func start_battle(enemy_id: String, opts: Dictionary = {}) -> String:
	if Content.enemy(enemy_id).is_empty():
		push_error("Combat : ennemi inconnu « %s »" % enemy_id)
		return "win"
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


## Pilote automatique des combats (mode `fast` des tests) : soin si besoin,
## technique si l'Élan le permet, sinon attaque.
func auto_battle_action(screen: BattleScreen) -> Dictionary:
	var hero: Dictionary = screen.model.hero
	if float(hero["hp"]) / float(hero["max_hp"]) < 0.35:
		for id in ["elixir", "tonic"]:
			if Game.item_count(id) > 0:
				return {"type": "item", "id": id}
	var skills: Array = hero.get("skills", [])
	for id in ["sunburst", "dawn_strike"]:
		if skills.has(id) and screen.model.can_use_skill(id):
			return {"type": "skill", "id": id}
	return {"type": "attack"}


## Défaite : on reprend à la dernière sauvegarde, ou au camp si aucune.
func _defeat() -> void:
	if Game.has_save() and Game.load_game():
		Game.notify("Tu reprends à la dernière stèle d'aube.", "heart")
	else:
		var start: Dictionary = Content.config.get("start", {})
		Game.heal_full()
		Game.map_id = str(start.get("map", Game.map_id))
		Game.cell = Vector2i(int(start["cell"][0]), int(start["cell"][1]))
		Game.notify("Tu reprends tes esprits sur la plage…", "heart")
	world.load_map(Game.map_id, Game.cell, Game.facing)
	await Screen.fade(0.0, 0.0 if fast else 0.6)


# --- Objectifs -----------------------------------------------------------------

func current_objective() -> Dictionary:
	for objective in Content.config.get("objectives", []):
		if Game.check(objective.get("when")) and not Game.check(objective.get("done", false)):
			return objective
	return {}


func _update_objective() -> void:
	if not in_game:
		return
	var objective := current_objective()
	hud.set_objective(Game.format_text(str(objective.get("text", ""))), _resolve_target(objective.get("target")))


func _update_target() -> void:
	hud.target = _resolve_target(current_objective().get("target"))


## Cible d'objectif : [x, y], id d'entité, ou liste d'ids (la première présente).
func _resolve_target(target: Variant) -> Variant:
	if typeof(target) == TYPE_ARRAY and target.size() == 2 and typeof(target[0]) != TYPE_STRING:
		return Vector2i(int(target[0]), int(target[1]))
	var ids: Array = target if typeof(target) == TYPE_ARRAY else [target]
	for id in ids:
		if typeof(id) == TYPE_STRING:
			var cell: Variant = world.entity_cell(id)
			if cell != null:
				return cell
	return null
