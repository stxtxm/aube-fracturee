extends Node2D
## Monde explorable : charge une carte de data/maps, place les entités, déplace
## le héros case par case, gère collisions, interactions, déclencheurs,
## rencontres, caméra, météo et teinte d'aube.
## Il ne lance rien lui-même : il émet des signaux que game_root.gd traite
## (scripts, combats). `controllable` est piloté par game_root.

signal interact_requested(entity: Dictionary)
signal trigger_entered(entity: Dictionary)
signal encounter(zone: Dictionary)
signal prompt_changed(text: String)
signal zone_entered(zone_name: String)
signal player_stepped(cell: Vector2i)

const MapView = preload("res://engine/world/map_view.gd")
const Actor = preload("res://engine/world/actor.gd")
const Prop = preload("res://engine/world/prop.gd")
const EntitySchema = preload("res://engine/world/entity_schema.gd")
const Guide = preload("res://engine/world/guide.gd")
const UI = preload("res://engine/ui/ui_theme.gd")
const TILE := 32
## Part minimale de la carte visible, en pixels de décor : règle le zoom selon l'écran.
const MIN_VIEW := Vector2(352.0, 296.0)
const RUN_FACTOR := 0.62
const TURN_DELAY := 0.085
const DEFAULT_PROMPTS := {
	"npc": "Parler", "shop": "Acheter", "stele": "Se soigner", "chest": "Ouvrir",
	"sign": "Lire", "prop": "Examiner",
}
const SOLID_BY_DEFAULT := ["npc", "shop", "stele", "chest", "prop", "sign"]

var map_id := ""
var map_data: Dictionary = {}
var map_view: MapView
var objects: Node2D
var player: Actor
var camera: Camera2D
## Petite lumière qui montre le chemin ; null tant que `game.json › guide › if` est faux.
var guide: Guide
var controllable := false
var size := Vector2i.ZERO
## id d'entité → nœud (Actor ou Prop). Seules les entités présentes y figurent.
var nodes: Dictionary = {}

var _grid: Array = []
var _entities: Array = []
## Les mêmes par identifiant.
var _defs: Dictionary = {}
var _stepping := false
var _held := 0.0
var _turn_timer := 0.0
var _bump_cooldown := 0.0
var _prompt := ""
var _zone_name := ""
var _tint: CanvasModulate
var _tint_tween: Tween
var _weather := "none"
var _rain: CPUParticles2D
var _lightning_timer := 0.0
var _shake_power := 0.0
var _shake_time := 0.0
var _follow: Node2D
var _camera_tween: Tween
var _wander: Dictionary = {}
var _fired_triggers: Dictionary = {}
var _route: AStarGrid2D
var _route_key: Array = []
var _route_cells: Array[Vector2i] = []


func _ready() -> void:
	Game.changed.connect(_on_game_changed)
	get_viewport().size_changed.connect(func() -> void:
		if camera != null:
			_frame_camera()
			_place_rain()
	)


func _on_game_changed(what: String) -> void:
	if what in ["flags", "items", "all"]:
		refresh_entities()


func load_map(id: String, at: Vector2i, facing: Vector2i = Vector2i.DOWN) -> void:
	for child in get_children():
		remove_child(child)
		child.queue_free()
	nodes.clear()
	guide = null
	_wander.clear()
	_fired_triggers.clear()
	_stepping = false  # un pas interrompu par le chargement ne finira jamais
	map_id = id
	map_data = Content.maps.get(id, {})
	var rows: Array = map_data.get("rows", [])
	size = Vector2i(str(rows[0]).length() if not rows.is_empty() else 0, rows.size())
	_grid = MapView.parse(rows, map_data.get("legend", {}))
	_entities = map_data.get("entities", [])
	_defs = {}
	for entity in _entities:
		_defs[str(entity.get("id"))] = entity
	if MapView.solid(tile_at(at)):
		# Sauvegarde d'une ancienne version : la case est devenue un mur, ou n'existe plus.
		at = _vec(map_data.get("spawn", {}).get("cell", [0, 0]))
	map_view = MapView.new()
	add_child(map_view)
	map_view.setup(id, _grid, size.x, size.y, Color(str(map_data.get("motes", "#fff0ad"))))
	objects = Node2D.new()
	objects.name = "Objects"
	objects.y_sort_enabled = true
	objects.z_index = 1
	add_child(objects)
	map_view.place_obstacles(objects)
	player = Actor.new(load(str(Content.config.get("hero", {}).get("sprite"))))
	player.id = "player"
	player.name = "Player"
	objects.add_child(player)
	player.place(at)
	player.face(facing)
	player.footstep.connect(_on_footstep)
	camera = Camera2D.new()
	_frame_camera()
	camera.position_smoothing_enabled = true
	camera.position_smoothing_speed = 7.0
	camera.limit_left = 0
	camera.limit_right = size.x * TILE
	add_child(camera)
	camera.make_current()
	_follow = player
	camera.global_position = player.global_position
	camera.reset_smoothing()
	_tint = CanvasModulate.new()
	add_child(_tint)
	_tint.color = dawn_color()
	_let_sun_in()
	_rain = null
	set_weather(str(_sky().get("weather", map_data.get("weather", "none"))))
	refresh_entities(false)
	_zone_name = _zone_name_at(at)
	Audio.play_music(str(map_data.get("music", "")))
	Audio.play_ambience(str(map_data.get("ambience", "")))
	Game.map_id = id
	Game.cell = at
	Game.facing = facing


# --- Requêtes --------------------------------------------------------------

func tile_at(at: Vector2i) -> int:
	if at.x < 0 or at.y < 0 or at.x >= size.x or at.y >= size.y:
		return MapView.Tile.WATER
	return int(_grid[at.y][at.x])


func is_blocked(at: Vector2i, ignore: Node = null) -> bool:
	if MapView.solid(tile_at(at)):
		return true
	if player != null and player != ignore and player.cell == at:
		return true
	for id in nodes:
		var entity := entity_def(id)
		if nodes[id] == ignore or not _is_solid(entity):
			continue
		if nodes[id] is Actor:
			if nodes[id].cell == at:
				return true
		elif cells_of(entity).has(at):
			return true
	return false


func entity_def(id: String) -> Dictionary:
	return _defs.get(id, {})


## Entité présente occupant cette case (hors déclencheurs, passages et simples ornements).
func entity_at(at: Vector2i) -> Dictionary:
	for id in nodes:
		var entity := entity_def(id)
		if entity.get("kind") in ["trigger", "exit"] or not (_is_solid(entity) or _can_interact(entity)):
			continue
		var occupied: Array = [nodes[id].cell] if nodes[id] is Actor else cells_of(entity)
		if occupied.has(at):
			return entity
	return {}


## Cases couvertes par une entité : `cell` est la case en bas à gauche de son emprise.
static func cells_of(entity: Dictionary) -> Array:
	var origin := _vec(entity.get("cell", [0, 0]))
	var footprint := _vec(entity.get("size", [1, 1]))
	var cells: Array = []
	for dy in footprint.y:
		for dx in footprint.x:
			cells.append(origin + Vector2i(dx, -dy))
	return cells


## Case actuelle d'un acteur ("player", "self" résolu par l'appelant, id d'entité).
func actor(id: String) -> Actor:
	if id == "player":
		return player
	var node: Variant = nodes.get(id)
	if node is Actor:
		return node
	if node != null and node.has_meta("keeper"):
		return node.get_meta("keeper")
	return null


func entity_cell(id: String) -> Variant:
	if id == "player":
		return player.cell
	if not nodes.has(id):
		return null
	if nodes[id] is Actor:
		return nodes[id].cell
	return _vec(entity_def(id).get("cell"))


func cell_to_screen(at: Vector2i) -> Vector2:
	return get_viewport().get_canvas_transform() * Actor.cell_center(at)


## Point de la carte où signaler ce qui se trouve en `at` : un gardien ou un étal occupe
## plusieurs cases et en fait trois de haut, on vise alors au-dessus de son milieu.
func above(at: Vector2i) -> Vector2:
	var width := int(entity_at(at).get("size", [1, 1])[0])
	return Actor.cell_center(at) + Vector2((width - 1) * 0.5, -1.5 if width > 1 else 0.0) * TILE


func facing_cell() -> Vector2i:
	return player.cell + player.facing


## Lumière du moment : la teinte propre à la carte, sinon le premier état de
## `game.json › dawn` dont la condition est vraie. `gain` > 1 éclaircit la nuit.
func dawn_color() -> Color:
	var sky := _sky()
	var gain := float(sky.get("gain", 1.0))
	var tint := Color(str(sky.get("tint", "#ffffff")))
	return Color(tint.r * gain, tint.g * gain, tint.b * gain)


## Le jour, quand une fin l'a ramené (`dawn › sun`) : une lumière rasante, partout où il pleuvait.
func _let_sun_in() -> void:
	if map_data.get("weather") != "rain" or not _sky().has("sun"):
		return
	var gradient := Gradient.new()
	gradient.set_color(0, Color(str(_sky()["sun"])))
	gradient.set_color(1, Color.BLACK)
	var texture := GradientTexture2D.new()
	texture.gradient = gradient
	texture.fill = GradientTexture2D.FILL_RADIAL
	texture.fill_from = Vector2(1.0, 0.0)
	texture.fill_to = Vector2(-0.3, 1.0)
	var light := TextureRect.new()
	light.texture = texture
	light.mouse_filter = Control.MOUSE_FILTER_IGNORE
	light.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	light.material = CanvasItemMaterial.new()
	light.material.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	var layer := CanvasLayer.new()
	layer.add_child(light)
	add_child(layer)


func _sky() -> Dictionary:
	if map_data.has("tint"):
		return {"tint": map_data["tint"]}
	for state in Content.config.get("dawn", []):
		if Game.check(state.get("if")):
			return state
	return {}


## Zoom qui montre assez de décor : large en portrait, proche en paysage.
func base_zoom() -> Vector2:
	var view := get_viewport_rect().size / MIN_VIEW
	return Vector2.ONE * clampf(minf(view.x, view.y), 1.6, 3.2)


## Règle la caméra sur l'écran. Au bord de la carte elle dépasse un peu : ni le héros,
## ni un gardien, ni une sortie ne reste caché sous le HUD ou les boutons.
func _frame_camera() -> void:
	camera.zoom = base_zoom()
	var cover := UI.hud_cover(get_viewport_rect().size) / camera.zoom.y
	camera.limit_top = -int(cover.x)
	camera.limit_bottom = size.y * TILE + int(cover.y)


# --- Guidage -----------------------------------------------------------------

## Case à rejoindre pour atteindre `target` (id d'entité ou liste d'ids) : la première
## présente ici, sinon la sortie qui mène à la carte où elle se trouve ; null si aucune.
func guide_cell(target: Variant) -> Variant:
	if target == null:
		return null
	var ids: Array = target if typeof(target) == TYPE_ARRAY else [target]
	ids = ids.filter(func(id: Variant) -> bool: return not Game.flag("chest:%s" % id))  # caisse déjà vidée
	for id in ids:
		var at: Variant = entity_cell(str(id))
		if at != null:
			return at
	for id in ids:
		var next := _map_toward(str(id))
		if next.is_empty():
			continue
		# Plusieurs passages peuvent mener au même quartier : le plus proche.
		var nearest: Variant = null
		for exit in exits():
			var at := _vec(exit["cell"])
			if exit["map"] == next and (nearest == null or player.cell.distance_squared_to(at) < player.cell.distance_squared_to(nearest)):
				nearest = at
		return nearest
	return null


## Prochaine carte sur le chemin de l'entité `id` : parcours en largeur, de passage
## ouvert en passage ouvert ; vide si elle est introuvable.
func _map_toward(id: String) -> String:
	var queue: Array = [[map_id, ""]]
	var seen := {map_id: true}
	while not queue.is_empty():
		var step: Array = queue.pop_front()
		for entity in Content.maps.get(step[0], {}).get("entities", []):
			if not Game.check(entity.get("if")):
				continue
			if str(entity.get("id")) == id and step[0] != map_id:
				return step[1]
			if entity.get("kind") == "exit" and not seen.has(entity["map"]):
				seen[entity["map"]] = true
				queue.append([entity["map"], entity["map"] if step[1].is_empty() else step[1]])
	return ""


## Trajet praticable du héros jusqu'à `goal`, cases comprises ; vide si rien n'y mène.
func route_to(goal: Vector2i) -> Array[Vector2i]:
	if _route == null or not _route.is_in_boundsv(goal):
		return []
	var key: Array = [player.cell, goal]
	if key != _route_key:
		_route_key = key
		# La cible (personnage, machine…) occupe sa case : on la libère le temps du calcul.
		var occupied := _route.is_point_solid(goal)
		_route.set_point_solid(goal, false)
		_route_cells = _route.get_id_path(player.cell, goal)
		_route.set_point_solid(goal, occupied)
	return _route_cells


func _rebuild_route() -> void:
	_route = AStarGrid2D.new()
	_route.region = Rect2i(Vector2i.ZERO, size)
	_route.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_NEVER
	_route.default_compute_heuristic = AStarGrid2D.HEURISTIC_MANHATTAN
	_route.default_estimate_heuristic = AStarGrid2D.HEURISTIC_MANHATTAN
	_route.update()
	for y in size.y:
		for x in size.x:
			if MapView.solid(tile_at(Vector2i(x, y))):
				_route.set_point_solid(Vector2i(x, y))
	for id in nodes:
		var entity := entity_def(id)
		# Un personnage qui se promène ne ferme pas un passage ; une sortie, elle, mène ailleurs :
		# le trajet ne la traverse que si elle est le but.
		if (_is_solid(entity) and not _wander.has(id)) or entity.get("kind") == "exit":
			for at in [nodes[id].cell] if nodes[id] is Actor else cells_of(entity):
				if _route.is_in_boundsv(at):
					_route.set_point_solid(at)
	_route_key = []


## Passages ouverts de la carte.
func exits() -> Array:
	return _entities.filter(func(entity: Dictionary) -> bool:
		return entity.get("kind") == "exit" and nodes.has(str(entity["id"])))


# --- Entités -----------------------------------------------------------------

## Fait apparaître/disparaître les entités selon leur condition « if » et
## met à jour leurs états (coffre ouvert, phare allumé…).
func refresh_entities(animate: bool = true) -> void:
	if objects == null:
		return
	for entity in _entities:
		var id := str(entity.get("id"))
		var present := Game.check(entity.get("if"))
		if present and not nodes.has(id):
			var node := _spawn(entity)
			if node != null:
				nodes[id] = node
				if animate and node is Actor:
					node.pop_in()
		elif not present and nodes.has(id):
			var node: Node = nodes[id]
			nodes.erase(id)
			if animate and node.has_method("dissolve"):
				node.dissolve()
			else:
				node.queue_free()
		if nodes.has(id) and nodes[id] is Prop:
			_apply_state(entity, nodes[id])
	_rebuild_route()
	_update_prompt()
	var light: Dictionary = Content.config.get("guide", {})
	if guide == null and not light.is_empty() and Game.check(light.get("if")):
		guide = Guide.new(self, Color(str(light["color"])))
		guide.position = player.position
		add_child(guide)


func _spawn(entity: Dictionary) -> Node2D:
	var kind := str(entity.get("kind"))
	var origin := _vec(entity.get("cell"))
	var footprint := _vec(entity.get("size", [1, 1]))
	var anchor := Vector2((origin.x + footprint.x * 0.5) * TILE, (origin.y + 1) * TILE - 1)
	match "trigger" if kind == "prop" and not entity.has("sprite") else kind:
		"trigger":
			var marker := Node2D.new()
			marker.name = str(entity.get("id"))
			objects.add_child(marker)
			return marker
		"exit":
			var floor_marks := Node2D.new()
			floor_marks.name = str(entity.get("id"))
			floor_marks.z_index = -1
			objects.add_child(floor_marks)
			var chevrons: Texture2D = load(EntitySchema.EXIT_SPRITES[str(entity["dir"])])
			for at: Vector2i in cells_of(entity):
				var chevron := Prop.new()
				chevron.position = Vector2((at.x + 0.5) * TILE, (at.y + 1) * TILE)
				floor_marks.add_child(chevron)
				chevron.setup(chevrons, 1.0)
			var pulse := floor_marks.create_tween().set_loops().set_trans(Tween.TRANS_SINE)
			pulse.tween_property(floor_marks, "modulate:a", 0.45, 0.7)
			pulse.tween_property(floor_marks, "modulate:a", 1.0, 0.7)
			return floor_marks
		"npc":
			var npc := Actor.new(load(str(entity["sprite"])))
			npc.id = str(entity["id"])
			npc.name = npc.id
			objects.add_child(npc)
			npc.place(origin)
			npc.face(Game.DIRS.get(str(entity.get("facing", "down")), Vector2i.DOWN))
			if int(entity.get("wander", 0)) > 0:
				_wander[npc.id] = {"home": origin, "radius": int(entity["wander"]), "timer": randf_range(1.5, 4.0)}
			return npc
		"shop":
			var stall := Prop.new()
			stall.name = str(entity["id"])
			stall.position = anchor
			objects.add_child(stall)
			var texture: Texture2D = load(str(entity.get("sprite", EntitySchema.DEFAULT_SPRITES["shop"])))
			stall.setup(texture, footprint.x + 1)
			var keeper := Actor.new(load(str(entity["keeper"])))
			keeper.id = stall.name
			keeper.position = Vector2(0, -22)
			keeper.cell = origin + Vector2i(int(footprint.x / 2), 0)
			stall.add_child(keeper)
			stall.set_meta("keeper", keeper)
			var front := Prop.new()
			stall.add_child(front)
			front.setup(texture, footprint.x + 1)
			front.fixed_frame = 1
			return stall
	var prop := Prop.new()
	prop.name = str(entity.get("id"))
	prop.position = anchor
	objects.add_child(prop)
	if not _is_solid(entity):
		prop.z_index = -1  # posé au sol : le héros marche dessus
	prop.setup(load(str(entity.get("sprite", EntitySchema.DEFAULT_SPRITES.get(kind, "")))), footprint.x + 1, float(entity.get("span", 0.0)))
	return prop


func _apply_state(entity: Dictionary, prop: Prop) -> void:
	var glow: Variant = entity.get("glow", "#ffd77a" if entity.get("kind") == "stele" else null)
	var frame := 1 if Game.flag("chest:%s" % entity.get("id")) else 0
	for state in entity.get("states", []):
		if Game.check(state.get("if")):
			frame = int(state.get("frame", frame))
			glow = state.get("glow", glow)
			break
	prop.fixed_frame = frame
	if glow != null and Color.html_is_valid(str(glow)):
		prop.set_glow(Color(str(glow)), float(entity.get("light", 46.0)))
	else:
		prop.clear_glow()


func _is_solid(entity: Dictionary) -> bool:
	return bool(entity.get("solid", SOLID_BY_DEFAULT.has(str(entity.get("kind")))))


# --- Déplacement du héros ------------------------------------------------

func _process(delta: float) -> void:
	_bump_cooldown = maxf(_bump_cooldown - delta, 0.0)
	_update_camera(delta)
	_update_weather(delta)
	if controllable:
		_update_wander(delta)
		if not _stepping:
			_read_movement(delta)
	if map_view != null and player != null:
		map_view.set_motes_center(player.position)


func _read_movement(delta: float) -> void:
	var dir := _input_dir()
	if dir == Vector2i.ZERO:
		_held = 0.0
		_turn_timer = 0.0
		player.stop()
		return
	if _held == 0.0 and dir != player.facing and not player.moving:
		# Pression brève dans une nouvelle direction : on se tourne sans avancer.
		player.face(dir)
		_turn_timer = TURN_DELAY
		_update_prompt()
	_held += delta
	if _turn_timer > 0.0:
		_turn_timer -= delta
		return
	_walk(dir)


func _walk(dir: Vector2i) -> void:
	_stepping = true
	while true:
		if is_blocked(player.cell + dir):
			player.face(dir)
			player.stop()
			if _bump_cooldown <= 0.0:
				_bump_cooldown = 0.3
				player.bump()
				Audio.play_sfx("bump", 1.0, -6.0)
			_update_prompt()
			break
		await player.step(dir, step_duration())
		if _after_step() or not controllable:
			break
		dir = _input_dir()
		if dir == Vector2i.ZERO:
			break
	if _input_dir() == Vector2i.ZERO or not controllable:
		player.stop()
	_stepping = false


func is_stepping() -> bool:
	return _stepping


func step_duration() -> float:
	return player.step_time * (RUN_FACTOR if is_running() else 1.0)


func is_running() -> bool:
	if Input.is_action_pressed("cancel"):
		return true
	return Controls.device == Controls.TOUCH and Controls.move_vector().length() > 0.92


func _input_dir() -> Vector2i:
	var v := Controls.move_vector()
	if v.length() < 0.3:
		return Vector2i.ZERO
	if absf(v.x) > absf(v.y):
		return Vector2i(int(signf(v.x)), 0)
	return Vector2i(0, int(signf(v.y)))


## Après chaque pas : herbes, déclencheurs, zones, rencontres.
## Renvoie vrai si la marche doit s'interrompre.
func _after_step() -> bool:
	Game.cell = player.cell
	Game.facing = player.facing
	Game.steps_since_battle += 1
	var in_grass := tile_at(player.cell) == MapView.Tile.TALL
	player.set_in_grass(in_grass)
	if in_grass:
		map_view.trigger_grass_rustle(player.cell)
	player_stepped.emit(player.cell)
	_update_prompt()
	var zone_name := _zone_name_at(player.cell)
	if zone_name != _zone_name:
		_zone_name = zone_name
		if not zone_name.is_empty():
			zone_entered.emit(zone_name)
	for entity in _entities:
		if not entity.get("kind") in ["trigger", "exit"] or not nodes.has(str(entity.get("id"))):
			continue
		var cells := cells_of(entity)
		# Seulement en entrant dans la zone, pas à chaque pas à l'intérieur.
		if cells.has(player.cell) and not cells.has(player.cell - player.facing):
			var id := str(entity["id"])
			if bool(entity.get("once", false)) and (_fired_triggers.has(id) or Game.flag("trigger:" + id)):
				continue
			_fired_triggers[id] = true
			player.stop()
			trigger_entered.emit(entity)
			return true
	if in_grass and _roll_encounter():
		return true
	return false


func _roll_encounter() -> bool:
	var grace := int(Content.config.get("battle", {}).get("encounter_grace_steps", 4))
	if Game.steps_since_battle < grace:
		return false
	for zone in map_data.get("zones", []):
		if not _zone_has(zone, player.cell) or not Game.check(zone.get("if")):
			continue
		var table: Dictionary = zone.get("encounters", {})
		if table.is_empty():
			continue
		# La probabilité grimpe doucement avec les pas : pas de longues séries vides.
		var rate := float(table.get("rate", 0.1)) * (1.0 + 0.08 * maxi(Game.steps_since_battle - grace, 0))
		if randf() < minf(rate, 0.5):
			player.stop()
			encounter.emit(zone)
			return true
	return false


func _zone_name_at(at: Vector2i) -> String:
	for zone in map_data.get("zones", []):
		if _zone_has(zone, at) and not str(zone.get("name", "")).is_empty():
			return str(zone["name"])
	return ""


static func _zone_has(zone: Dictionary, at: Vector2i) -> bool:
	var r: Array = zone.get("rect", [0, 0, 0, 0])
	return Rect2i(int(r[0]), int(r[1]), int(r[2]), int(r[3])).has_point(at)


## Interaction avec ce qui se trouve devant le héros (bouton A).
func try_interact() -> bool:
	if not controllable or _stepping:
		return false
	var entity := entity_at(facing_cell())
	if entity.is_empty() or not _can_interact(entity):
		return false
	var node: Variant = actor(str(entity.get("id")))
	if node != null and node != player:
		node.face_toward(player.cell)
	interact_requested.emit(entity)
	return true


func _can_interact(entity: Dictionary) -> bool:
	var kind := str(entity.get("kind"))
	if kind == "chest":
		return not Game.flag("chest:%s" % entity.get("id"))
	return entity.has("interact") or kind in ["shop", "stele", "sign", "chest"]


func _update_prompt() -> void:
	var text := ""
	if player != null:
		var entity := entity_at(facing_cell())
		if not entity.is_empty() and _can_interact(entity):
			text = str(entity.get("prompt", DEFAULT_PROMPTS.get(str(entity.get("kind")), "Examiner")))
	if text != _prompt:
		_prompt = text
		prompt_changed.emit(text)


func current_prompt() -> String:
	return _prompt


func _update_wander(delta: float) -> void:
	for id in _wander:
		var npc: Actor = nodes.get(id)
		if npc == null or npc.moving:
			continue
		var data: Dictionary = _wander[id]
		data["timer"] -= delta
		if data["timer"] > 0.0:
			continue
		data["timer"] = randf_range(2.0, 4.5)
		var dir: Vector2i = [Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT].pick_random()
		var target := npc.cell + dir
		var home: Vector2i = data["home"]
		if absi(target.x - home.x) + absi(target.y - home.y) <= int(data["radius"]) and not is_blocked(target, npc) and target != facing_cell():
			npc.step_time = 0.3
			_npc_step(npc, dir)
		else:
			npc.face(dir)


func _npc_step(npc: Actor, dir: Vector2i) -> void:
	await npc.step(dir)
	npc.stop()
	_update_prompt()


func _on_footstep(pos: Vector2) -> void:
	var grass := tile_at(player.cell) == MapView.Tile.TALL
	Audio.play_sfx("step", randf_range(0.85, 1.1) * (0.8 if grass else 1.0), -10.0)
	if map_view != null and grass:
		map_view.trigger_grass_rustle(Vector2i(pos / TILE))


# --- Caméra, teinte, météo -----------------------------------------------

func shake(power: float = 4.0, time: float = 0.3) -> void:
	_shake_power = maxf(_shake_power, power)
	_shake_time = maxf(_shake_time, time)


## Déplace la caméra vers une case (ou suit un acteur) ; awaitable.
func camera_to(target: Variant, time: float = 0.8, zoom: float = 0.0) -> void:
	if _camera_tween != null and _camera_tween.is_valid():
		_camera_tween.kill()
	_camera_tween = create_tween().set_parallel().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	if target is Node2D:
		_follow = target
		_camera_tween.tween_property(camera, "global_position", target.global_position, maxf(time, 0.01))
	elif target is Vector2i or target is Vector2:
		_follow = null
		var point: Vector2 = Actor.cell_center(target) if target is Vector2i else target
		_camera_tween.tween_property(camera, "global_position", point, maxf(time, 0.01))
	if zoom > 0.0:
		_camera_tween.tween_property(camera, "zoom", Vector2(zoom, zoom), maxf(time, 0.01))
	await _camera_tween.finished


func camera_follow(node: Node2D) -> void:
	_follow = node


func reset_camera(time: float = 0.5) -> void:
	await camera_to(player, time, base_zoom().x)


func _update_camera(delta: float) -> void:
	if camera == null:
		return
	var tweening := _camera_tween != null and _camera_tween.is_valid() and _camera_tween.is_running()
	if _follow != null and is_instance_valid(_follow) and not tweening:
		camera.global_position = _follow.global_position
	if _shake_time > 0.0:
		_shake_time -= delta
		camera.offset = Vector2(randf_range(-1, 1), randf_range(-1, 1)) * _shake_power
		_shake_power = lerpf(_shake_power, 0.0, clampf(delta * 6.0, 0.0, 1.0))
	else:
		camera.offset = Vector2.ZERO


func tint_to(color: Color, time: float = 1.0) -> void:
	if _tint_tween != null and _tint_tween.is_valid():
		_tint_tween.kill()
	_tint_tween = create_tween()
	_tint_tween.tween_property(_tint, "color", color, maxf(time, 0.01))
	await _tint_tween.finished


func set_weather(type: String) -> void:
	_weather = type
	if _rain != null:
		_rain.queue_free()
		_rain = null
	Audio.play_rain(type != "none")
	if type == "none":
		return
	_rain = CPUParticles2D.new()
	_rain.preprocess = 0.6
	_rain.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
	_place_rain()
	_rain.direction = Vector2(-0.25, 1)
	_rain.spread = 3.0
	_rain.gravity = Vector2.ZERO
	_rain.initial_velocity_min = 520.0
	_rain.initial_velocity_max = 640.0
	_rain.particle_flag_align_y = true
	_rain.scale_amount_min = 0.25
	_rain.scale_amount_max = 0.4
	_rain.color = Color(0.78, 0.86, 1.0, 0.42)
	_rain.z_index = 10
	_rain.texture = rain_texture()
	camera.add_child(_rain)
	_lightning_timer = randf_range(4.0, 8.0)


## La pluie couvre tout l'écran, quels que soient son format et le zoom.
func _place_rain() -> void:
	if _rain == null:
		return
	var view := get_viewport_rect().size / base_zoom()
	_rain.emission_rect_extents = Vector2(view.x * 0.5 + 40.0, 10.0)
	_rain.position = Vector2(20.0, -view.y * 0.5 - 20.0)
	_rain.lifetime = maxf(view.y / 520.0, 0.3)
	_rain.amount = maxi(int(view.x * view.y * (0.0012 if _weather == "storm" else 0.0007)), 20)


func _update_weather(delta: float) -> void:
	if _weather != "storm":
		return
	_lightning_timer -= delta
	if _lightning_timer <= 0.0:
		_lightning_timer = randf_range(6.0, 11.0)
		Screen.flash(Color(0.85, 0.9, 1.0, 0.55), 0.35)
		Audio.play_sfx("thunder", randf_range(0.9, 1.05), -4.0)


## Trait de pluie, dessiné quatre fois plus grand que dans le décor.
static func rain_texture() -> Texture2D:
	var image := Image.create(4, 64, false, Image.FORMAT_RGBA8)
	for y in 64:
		for x in 4:
			image.set_pixel(x, y, Color(1, 1, 1, sin(PI * y / 63.0) * (1.0 if x in [1, 2] else 0.35)))
	return ImageTexture.create_from_image(image)


static func _vec(value: Variant) -> Vector2i:
	if typeof(value) == TYPE_ARRAY and value.size() == 2:
		return Vector2i(int(value[0]), int(value[1]))
	return Vector2i.ZERO
