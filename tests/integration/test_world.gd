extends "res://tests/lib/test_case.gd"
## Monde : déplacement case par case, collisions, invites, déclencheurs,
## rencontres, entités réactives aux drapeaux.

const World = preload("res://engine/world/world.gd")
const UI = preload("res://engine/ui/ui_theme.gd")

var world: World


func before_each() -> void:
	Game.set_flag("intro_done")
	world = add(World.new())
	world.load_map("quai", Vector2i(24, 17), Vector2i.RIGHT)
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
	ok(world.player.cell.y > 17, "le héros descend (%s)" % world.player.cell)
	eq(world.player.cell.x, 24, "sans dériver")
	eq(Game.cell, world.player.cell, "position reportée dans l'état de partie")


func test_tap_turns_without_moving() -> void:
	world.player.face(Vector2i.RIGHT)
	_set_action("move_left", true)
	await frames(2)
	_set_action("move_left", false)
	await seconds(0.2)
	eq(world.player.facing, Vector2i.LEFT, "le héros se tourne")
	eq(world.player.cell, Vector2i(24, 17), "sans avancer")


func test_solid_entities_block() -> void:
	world.player.place(Vector2i(25, 15))
	await _hold("move_up", 0.4)
	eq(world.player.cell, Vector2i(25, 15), "la borne bloque le passage")
	eq(world.player.facing, Vector2i.UP, "mais le héros lui fait face")
	eq(world.current_prompt(), "Se poser", "invite d'interaction")


func test_interaction_emits_entity() -> void:
	world.player.place(Vector2i(25, 15))
	world.player.face(Vector2i.UP)
	var got: Array = []
	world.interact_requested.connect(func(entity: Dictionary) -> void: got.append(entity["id"]))
	ok(world.try_interact(), "interaction acceptée")
	eq(got, ["borne_quai"], "entité transmise")
	world.player.face(Vector2i.LEFT)
	ok(not world.try_interact(), "rien devant le héros")


func test_npc_turns_to_player() -> void:
	world.player.place(Vector2i(26, 17))
	world.player.face(Vector2i.UP)
	ok(world.try_interact(), "parler à Orso")
	eq(world.actor("orso").facing, Vector2i.DOWN, "Orso se tourne vers le héros")


func test_trigger_fires_on_entry() -> void:
	var fired: Array = []
	world.trigger_entered.connect(func(entity: Dictionary) -> void: fired.append(entity["id"]))
	Game.set_flag("arme")
	world.player.place(Vector2i(19, 18))
	await _hold("move_left", 0.25)
	eq(fired, ["test_parasites"], "le tutoriel se déclenche en entrant dans le dédale")
	Game.set_flag("premier_combat")
	ok(not world.nodes.has("test_parasites"), "puis disparaît une fois le combat fait")


func test_rain_plays_over_the_district() -> void:
	eq(Audio.current_ambience, "waves_loop", "l'ambiance du quartier n'est pas remplacée")
	ok(Audio._rain.playing, "la pluie s'entend en même temps")
	world.load_map("metro", Vector2i(8, 12))
	ok(not Audio._rain.playing, "il ne pleut pas sous terre")


func test_encounters_on_infested_ground() -> void:
	Game.set_flag("premier_combat")
	seed(1234)
	var zones: Array = []
	world.encounter.connect(func(zone: Dictionary) -> void: zones.append(zone["id"]))
	world.player.place(Vector2i(10, 18))
	Game.steps_since_battle = 10
	for i in 30:
		if not zones.is_empty():
			break
		await _hold("move_right" if i % 2 == 0 else "move_left", 0.15)
	ok(not zones.is_empty(), "une rencontre finit par arriver")
	if not zones.is_empty():
		eq(zones[0], "dedale", "dans la bonne zone")


func test_entities_follow_flags() -> void:
	ok(world.nodes.has("collecteur"), "gardien présent")
	Game.set_flag("collecteur_vaincu")
	ok(not world.nodes.has("collecteur"), "gardien vaincu")
	ok(world.nodes.has("coffre_quai_1"), "coffre présent")
	eq(world.nodes["coffre_quai_1"].fixed_frame, 0, "coffre fermé")
	Game.set_flag("chest:coffre_quai_1")
	eq(world.nodes["coffre_quai_1"].fixed_frame, 1, "coffre ouvert")
	eq(world.nodes["lampadaire_quai"].fixed_frame, 0, "lampadaire éteint")
	Game.set_flag("fin_rallumer")
	eq(world.nodes["lampadaire_quai"].fixed_frame, 1, "lampadaire rallumé")


func test_sky_follows_the_ending() -> void:
	var night := world.dawn_color()
	Game.set_flag("fin_eteindre")
	ok(world.dawn_color().get_luminance() > night.get_luminance(), "le jour se lève sur le quai")
	world.load_map("quai", Vector2i(16, 27))
	ok(world.find_children("*", "TextureRect", true, false).size() == 1, "et le soleil entre là où il pleuvait")
	world.load_map("souvenir", Vector2i(10, 9))
	eq(world.dawn_color(), Color("#fff6e0"), "un souvenir garde sa propre lumière")


func test_map_edges_stay_clear_of_the_hud() -> void:
	for size: Vector2i in [Vector2i(540, 1212), Vector2i(1280, 720)]:
		tree.root.size = size
		await frames(2)
		var view := world.get_viewport_rect().size
		var cover := UI.hud_cover(view)
		world.load_map("neons", Vector2i(27, 1))
		await frames(2)
		ok(world.cell_to_screen(Vector2i(27, 0)).y > cover.x, "la sortie nord n'est pas sous les plaques (%s)" % size)
		world.load_map("neons", Vector2i(27, 40))
		await frames(2)
		ok(world.cell_to_screen(Vector2i(27, 41)).y < view.y - cover.y, "ni la sortie sud sous les boutons (%s)" % size)
	tree.root.size = Vector2i(1280, 720)


func test_arrow_crosses_districts() -> void:
	Game.set_flag("arme")
	eq(world.guide_cell("orso"), Vector2i(26, 16), "cible présente ici")
	eq(world.guide_cell("etal_mira"), Vector2i(21, 0), "cible ailleurs : la sortie qui y mène")
	eq(world.guide_cell(["fusible_absent", "borne_quai"]), Vector2i(25, 14), "première cible qui existe")
	eq(world.guide_cell("dossier_ines"), null, "quartier encore fermé : pas de fausse piste")
	Game.set_flag("chest:coffre_quai_1")
	eq(world.guide_cell("coffre_quai_1"), null, "caisse vidée : plus rien à montrer")
	var route := world.route_to(Vector2i(26, 16))
	eq(route[0], world.player.cell, "le trajet part du héros")
	eq(route[-1], Vector2i(26, 16), "et finit sur la cible")
	ok(world.route_to(Vector2i(99, 99)).is_empty(), "hors carte : aucun trajet")


func test_loading_never_leaves_the_hero_stuck() -> void:
	world._stepping = true  # chargement au milieu d'un pas
	world.load_map("neons", Vector2i(500, 500))
	eq(world.player.cell, Vector2i(27, 36), "case disparue : retour à l'entrée du quartier")
	world.controllable = true
	await _hold("move_up", 0.4)
	ne(world.player.cell, Vector2i(27, 36), "et le héros marche")


func test_ornaments_do_not_hide_what_is_behind() -> void:
	world.load_map("neons", Vector2i(23, 39), Vector2i.UP)
	eq(world.entity_at(Vector2i(23, 38)).get("id"), "porte_sud_2", "la porte, pas l'enseigne")
