extends "res://tests/lib/test_case.gd"
## Monde : déplacement case par case, collisions, invites, déclencheurs,
## rencontres, entités réactives aux drapeaux.

const World = preload("res://engine/world/world.gd")

var world: World


func before_each() -> void:
	Game.set_flag("intro_done")
	world = add(World.new())
	world.load_map("island", Vector2i(10, 9), Vector2i.RIGHT)
	world.controllable = true
	await frames(2)


func after_each() -> void:
	for action in ["move_up", "move_down", "move_left", "move_right", "cancel"]:
		_set_action(action, false)


func _set_action(action: String, pressed: bool) -> void:
	var event := InputEventAction.new()
	event.action = action
	event.pressed = pressed
	event.strength = 1.0 if pressed else 0.0
	Input.parse_input_event(event)


func _hold(action: String, seconds: float) -> void:
	_set_action(action, true)
	await seconds(seconds)
	_set_action(action, false)
	await until(func() -> bool: return not world.player.moving and not world._stepping, 2.0)


func test_walks_on_grid() -> void:
	await _hold("move_down", 0.5)
	ok(world.player.cell.y > 9, "le héros descend (%s)" % world.player.cell)
	eq(world.player.cell.x, 10, "sans dériver")
	eq(Game.cell, world.player.cell, "position reportée dans l'état de partie")


func test_tap_turns_without_moving() -> void:
	world.player.face(Vector2i.RIGHT)
	_set_action("move_left", true)
	await frames(2)
	_set_action("move_left", false)
	await seconds(0.2)
	eq(world.player.facing, Vector2i.LEFT, "le héros se tourne")
	eq(world.player.cell, Vector2i(10, 9), "sans avancer")


func test_solid_entities_block() -> void:
	world.player.place(Vector2i(11, 9))
	await _hold("move_up", 0.4)
	eq(world.player.cell, Vector2i(11, 9), "la stèle bloque le passage")
	eq(world.player.facing, Vector2i.UP, "mais le héros lui fait face")
	eq(world.current_prompt(), "Se reposer", "invite d'interaction")


func test_interaction_emits_entity() -> void:
	world.player.place(Vector2i(11, 9))
	world.player.face(Vector2i.UP)
	var got: Array = []
	world.interact_requested.connect(func(entity: Dictionary) -> void: got.append(entity["id"]))
	ok(world.try_interact(), "interaction acceptée")
	eq(got, ["camp_stele"], "entité transmise")
	world.player.face(Vector2i.LEFT)
	ok(not world.try_interact(), "rien devant le héros")


func test_npc_turns_to_player() -> void:
	world.player.place(Vector2i(13, 10))
	world.player.face(Vector2i.UP)
	ok(world.try_interact(), "parler à Orso")
	eq(world.actor("orso").facing, Vector2i.DOWN, "Orso se tourne vers le héros")


func test_trigger_fires_on_entry() -> void:
	var fired: Array = []
	world.trigger_entered.connect(func(entity: Dictionary) -> void: fired.append(entity["id"]))
	world.player.place(Vector2i(9, 13))
	await _hold("move_down", 0.25)
	eq(fired, ["tutorial_grass"], "le tutoriel se déclenche en entrant dans les herbes")
	Game.set_flag("first_battle_done")
	ok(not world.nodes.has("tutorial_grass"), "puis disparaît une fois le combat fait")


func test_encounters_in_tall_grass() -> void:
	Game.set_flag("first_battle_done")
	seed(1234)
	var zones: Array = []
	world.encounter.connect(func(zone: Dictionary) -> void: zones.append(zone["id"]))
	world.player.place(Vector2i(10, 16))
	Game.steps_since_battle = 10
	for i in 30:
		if not zones.is_empty():
			break
		await _hold("move_right" if i % 2 == 0 else "move_left", 0.15)
	ok(not zones.is_empty(), "une rencontre finit par arriver")
	if not zones.is_empty():
		eq(zones[0], "meadow_west", "dans la bonne zone")


func test_entities_follow_flags() -> void:
	ok(world.nodes.has("fracture_prairie"), "fissure présente")
	Game.set_flag("fracture_prairie")
	ok(not world.nodes.has("fracture_prairie"), "fissure refermée")
	ok(world.nodes.has("chest_beach"), "coffre présent")
	eq(world.nodes["chest_beach"].fixed_frame, 0, "coffre fermé")
	Game.set_flag("chest:chest_beach")
	eq(world.nodes["chest_beach"].fixed_frame, 1, "coffre ouvert")
	eq(world.nodes["lighthouse"].fixed_frame, 0, "phare éteint")
	Game.set_flag("dawn_restored")
	eq(world.nodes["lighthouse"].fixed_frame, 1, "phare allumé")


func test_dawn_tint_follows_shards() -> void:
	var before := world.dawn_color()
	Game.add_item("dawn_shard")
	ne(world.dawn_color(), before, "un éclat éclaircit l'aube")
	Game.set_flag("dawn_restored")
	eq(world.dawn_color(), Color.WHITE, "aube complète")
