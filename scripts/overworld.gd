extends Node2D

const UiStyle = preload("res://scripts/ui_style.gd")
const Hero = preload("res://scripts/overworld_hero.gd")
const BattleScene = preload("res://scenes/Battle.tscn")
const UpdateService = preload("res://scripts/update_service.gd")
const UpdatePanel = preload("res://scripts/update_panel.gd")
const BOLD_FONT = preload("res://fonts/LiberationSerif-Bold.ttf")
const REGULAR_FONT = preload("res://fonts/LiberationSerif-Regular.ttf")

const TILE := 32
const MAP_W := 56
const MAP_H := 44

const BLOCKED := ["#", "~", "^", "S"]

const COL_GRASS := Color("#2d4735")
const COL_GRASS_DARK := Color("#29412f")
const COL_PATH := Color("#5c4e39")
const COL_PATH_DARK := Color("#524634")
const COL_WATER := Color("#1c3348")
const COL_WATER_DEEP := Color("#15283a")
const COL_STONE := Color("#55554f")
const COL_STONE_DARK := Color("#3d403c")
const COL_CANOPY := Color("#3a6645")
const COL_CANOPY_DARK := Color("#2a4a33")
const COL_TRUNK := Color("#241a12")
const COL_TALL_GRASS := Color("#35593c")
const COL_TALL_GRASS_BLADE := Color("#4f8254")
const COL_MOUNTAIN := Color("#5a5a54")
const COL_MOUNTAIN_DARK := Color("#454540")

const DEFAULT_HINT := "ZQSD / flèches pour marcher · les hautes herbes cachent des monstres"
const ENCOUNTER_IDS: Array[String] = ["wraith", "wolf", "golem"]
const BOSS_DEFS := [
	{"enemy_id": "wraith", "label": "Spectre"},
	{"enemy_id": "wolf", "label": "Loup"},
	{"enemy_id": "golem", "label": "Gardien"},
]

var map_seed: int = -1
var rng := RandomNumberGenerator.new()

var tiles: Array = []
var enemies: Array = []
var grid_pos := Vector2i.ZERO
var spawn_pos := Vector2i.ZERO
var moving := false
var battle_active := false

var hero: Node2D
var camera: Camera2D
var hud_layer: CanvasLayer
var intro_overlay: Control
var start_button: Button
var ending_overlay: Control
var ending_title: Label
var ending_replay_button: Button
var ending_quit_button: Button
var shrine_open := false
var ending_shown := false
var status_label: Label
var hint_label: Label
var dpad: Control
var battle_layer: CanvasLayer
var battle = null
var updater = null
var update_panel = null
var update_button: Button = null
var build_label: Label = null
var remote_manifest: Dictionary = {}
var auto_download_started := false
var download_ready := false

var touch_dir := Vector2i.ZERO
var step_player: AudioStreamPlayer
var sfx := {}
var muted := false

# Rencontres aléatoires
var encounter_steps := 0
var encounter_threshold := 8
var next_random_encounter := 10


func _ready() -> void:
	_build_map()
	_build_hero()
	_build_camera()
	_build_audio()
	_build_hud()
	_build_intro()
	_build_ending()
	_build_updater()
	_confirm_pack_boot()


func _process(_delta: float) -> void:
	if moving or battle_active:
		return
	if intro_overlay != null and intro_overlay.visible and intro_overlay.modulate.a > 0.5:
		return
	if update_panel != null and ((update_panel.has_method("blocks_gameplay") and update_panel.blocks_gameplay()) or (not update_panel.has_method("blocks_gameplay") and update_panel.is_open())):
		return
	if ending_overlay != null and ending_overlay.visible:
		return
	var dir := touch_dir
	if dir == Vector2i.ZERO:
		dir = _held_direction()
	if dir != Vector2i.ZERO:
		try_step(dir)


func _held_direction() -> Vector2i:
	if Input.is_physical_key_pressed(KEY_UP) or Input.is_physical_key_pressed(KEY_W):
		return Vector2i(0, -1)
	if Input.is_physical_key_pressed(KEY_DOWN) or Input.is_physical_key_pressed(KEY_S):
		return Vector2i(0, 1)
	if Input.is_physical_key_pressed(KEY_LEFT) or Input.is_physical_key_pressed(KEY_A):
		return Vector2i(-1, 0)
	if Input.is_physical_key_pressed(KEY_RIGHT) or Input.is_physical_key_pressed(KEY_D):
		return Vector2i(1, 0)
	return Vector2i.ZERO


func _unhandled_input(event: InputEvent) -> void:
	if not (event is InputEventKey) or not event.pressed or event.echo:
		return
	if battle_active:
		return
	if intro_overlay != null and intro_overlay.visible and intro_overlay.modulate.a > 0.5:
		return
	if update_panel != null and ((update_panel.has_method("blocks_gameplay") and update_panel.blocks_gameplay()) or (not update_panel.has_method("blocks_gameplay") and update_panel.is_open())):
		return
	if ending_overlay != null and ending_overlay.visible:
		return
	match (event as InputEventKey).physical_keycode:
		KEY_UP, KEY_W:
			try_step(Vector2i(0, -1))
		KEY_DOWN, KEY_S:
			try_step(Vector2i(0, 1))
		KEY_LEFT, KEY_A:
			try_step(Vector2i(-1, 0))
		KEY_RIGHT, KEY_D:
			try_step(Vector2i(1, 0))


# ---------------------------------------------------------------- carte procédurale

func _build_map() -> void:
	if map_seed == -1:
		rng.randomize()
		map_seed = rng.seed
	else:
		rng.seed = map_seed

	var ok := false
	for attempt in 12:
		_generate_tiles()
		_place_shrine()
		_place_spawn()
		_place_bosses()
		if _validate_map():
			ok = true
			break
		map_seed = int(rng.randi())
		rng.seed = map_seed
	if not ok:
		# Repli sûr : carte ouverte avec chemin garanti.
		_generate_fallback()
		_place_shrine()
		_place_spawn()
		_place_bosses()

	grid_pos = spawn_pos
	_reset_encounters()
	queue_redraw()


func _reset_encounters() -> void:
	encounter_steps = 0
	next_random_encounter = rng.randi_range(6, 14)


func _generate_tiles() -> void:
	tiles.clear()
	for y in MAP_H:
		var row: Array = []
		for x in MAP_W:
			row.append(".")
		tiles.append(row)

	# Bordure montagneuse.
	for x in MAP_W:
		_set_tile(Vector2i(x, 0), "^")
		_set_tile(Vector2i(x, MAP_H - 1), "^")
		if x % 3 != 1:
			_set_tile(Vector2i(x, 1), "^")
			_set_tile(Vector2i(x, MAP_H - 2), "^")
	for y in MAP_H:
		_set_tile(Vector2i(0, y), "^")
		_set_tile(Vector2i(MAP_W - 1, y), "^")
		if y % 4 != 2:
			_set_tile(Vector2i(1, y), "^")
			_set_tile(Vector2i(MAP_W - 2, y), "^")

	_scatter_blobs("~", rng.randi_range(3, 5), 5, 12)
	_scatter_blobs("#", rng.randi_range(8, 13), 4, 10)
	_scatter_blobs(",", rng.randi_range(10, 16), 5, 14)
	_carve_paths()
	_smooth_tall_grass()


func _generate_fallback() -> void:
	tiles.clear()
	for y in MAP_H:
		var row: Array = []
		for x in MAP_W:
			var t := "."
			if x == 0 or y == 0 or x == MAP_W - 1 or y == MAP_H - 1:
				t = "^"
			row.append(t)
		tiles.append(row)
	for y in range(4, MAP_H - 4):
		_set_tile(Vector2i(MAP_W / 2, y), "=")
	for x in range(4, MAP_W - 4):
		_set_tile(Vector2i(x, MAP_H / 2), "=")
	for y in range(8, 18):
		for x in range(8, 20):
			if _in_bounds(Vector2i(x, y)):
				_set_tile(Vector2i(x, y), ",")


func _in_bounds(cell: Vector2i) -> bool:
	return cell.x >= 0 and cell.y >= 0 and cell.x < MAP_W and cell.y < MAP_H


func _tile_at(cell: Vector2i) -> String:
	if not _in_bounds(cell):
		return "^"
	return str(tiles[cell.y][cell.x])


func _set_tile(cell: Vector2i, kind: String) -> void:
	if _in_bounds(cell):
		tiles[cell.y][cell.x] = kind


func _scatter_blobs(kind: String, count: int, min_size: int, max_size: int) -> void:
	for _i in count:
		var cx := rng.randi_range(4, MAP_W - 5)
		var cy := rng.randi_range(4, MAP_H - 5)
		var size := rng.randi_range(min_size, max_size)
		var cell := Vector2i(cx, cy)
		for _s in size:
			if _in_bounds(cell) and _tile_at(cell) != "^":
				_set_tile(cell, kind)
			var dir: Vector2i = [Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT][rng.randi_range(0, 3)]
			cell += dir
			if cell.x < 3 or cell.y < 3 or cell.x > MAP_W - 4 or cell.y > MAP_H - 4:
				cell = Vector2i(cx, cy)


func _carve_paths() -> void:
	# Quelques chemins sinueux pour donner une structure lisible.
	var anchors: Array[Vector2i] = [
		Vector2i(rng.randi_range(6, 12), rng.randi_range(MAP_H - 10, MAP_H - 6)),
		Vector2i(rng.randi_range(MAP_W / 2 - 4, MAP_W / 2 + 4), rng.randi_range(MAP_H / 2 - 4, MAP_H / 2 + 4)),
		Vector2i(rng.randi_range(MAP_W - 14, MAP_W - 7), rng.randi_range(6, 12)),
		Vector2i(rng.randi_range(8, 16), rng.randi_range(8, 14)),
		Vector2i(rng.randi_range(MAP_W - 16, MAP_W - 8), rng.randi_range(MAP_H - 14, MAP_H - 8)),
	]
	for i in range(anchors.size() - 1):
		_carve_path_between(anchors[i], anchors[i + 1])
	# Un chemin horizontal supplémentaire pour la lisibilité.
	_carve_path_between(
		Vector2i(5, MAP_H / 2),
		Vector2i(MAP_W - 6, MAP_H / 2 + rng.randi_range(-3, 3))
	)


func _carve_path_between(from: Vector2i, to: Vector2i) -> void:
	var cur := from
	var guard := 0
	while cur != to and guard < 500:
		guard += 1
		_paint_path(cur)
		var options: Array[Vector2i] = []
		var dx := signi(to.x - cur.x)
		var dy := signi(to.y - cur.y)
		if dx != 0:
			options.append(Vector2i(dx, 0))
			options.append(Vector2i(dx, 0))
		if dy != 0:
			options.append(Vector2i(0, dy))
			options.append(Vector2i(0, dy))
		# Un peu d'errance pour le côté old school.
		options.append([Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT][rng.randi_range(0, 3)])
		var dir: Vector2i = options[rng.randi_range(0, options.size() - 1)]
		var next := cur + dir
		if next.x < 3 or next.y < 3 or next.x > MAP_W - 4 or next.y > MAP_H - 4:
			continue
		cur = next
	_paint_path(to)


func _paint_path(cell: Vector2i) -> void:
	for dy in range(-1, 2):
		for dx in range(-1, 2):
			var c := cell + Vector2i(dx, dy)
			if not _in_bounds(c):
				continue
			var t := _tile_at(c)
			if t == "^":
				continue
			if abs(dx) + abs(dy) <= 1:
				_set_tile(c, "=")
			elif t == "#" or t == "~":
				_set_tile(c, ".")


func _smooth_tall_grass() -> void:
	# Évite les herbes isolées sur chemin/eau.
	for y in MAP_H:
		for x in MAP_W:
			var c := Vector2i(x, y)
			if _tile_at(c) != ",":
				continue
			var near_open := 0
			for d: Vector2i in [Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT]:
				var t := _tile_at(c + d)
				if t == "." or t == "," or t == "=":
					near_open += 1
			if near_open == 0:
				_set_tile(c, ".")


func _place_shrine() -> void:
	# Sanctuaire dans le quart nord, sur une zone dégagée.
	var center := Vector2i(rng.randi_range(MAP_W / 2 - 6, MAP_W / 2 + 6), rng.randi_range(6, 10))
	for y in range(center.y - 2, center.y + 3):
		for x in range(center.x - 2, center.x + 3):
			var c := Vector2i(x, y)
			if not _in_bounds(c) or _tile_at(c) == "^":
				continue
			if abs(x - center.x) <= 1 and abs(y - center.y) <= 1:
				_set_tile(c, "S")
			else:
				_set_tile(c, "=")
	# Accès au sud.
	for y in range(center.y + 2, center.y + 8):
		var c := Vector2i(center.x, y)
		if _in_bounds(c) and _tile_at(c) != "^":
			_set_tile(c, "=")
		var c2 := Vector2i(center.x - 1, y)
		if _in_bounds(c2) and _tile_at(c2) != "^" and _tile_at(c2) != "S":
			_set_tile(c2, "=")


func _place_spawn() -> void:
	var candidates: Array[Vector2i] = []
	for y in range(MAP_H - 10, MAP_H - 4):
		for x in range(6, MAP_W - 6):
			var c := Vector2i(x, y)
			if _is_walkable_for_spawn(c):
				candidates.append(c)
	if candidates.is_empty():
		for y in MAP_H:
			for x in MAP_W:
				var c := Vector2i(x, y)
				if _is_walkable_for_spawn(c):
					candidates.append(c)
	spawn_pos = candidates[rng.randi_range(0, candidates.size() - 1)] if not candidates.is_empty() else Vector2i(MAP_W / 2, MAP_H - 6)
	# Petite clairière de départ.
	for dy in range(-1, 2):
		for dx in range(-1, 2):
			var c := spawn_pos + Vector2i(dx, dy)
			if _in_bounds(c) and _tile_at(c) in [".", ",", "#"]:
				_set_tile(c, "." if abs(dx) + abs(dy) > 0 else "=")


func _is_walkable_for_spawn(cell: Vector2i) -> bool:
	var t := _tile_at(cell)
	return t == "." or t == "=" or t == ","


func _place_bosses() -> void:
	enemies.clear()
	var reachable: Array[Vector2i] = _reachable_cells(spawn_pos, true)
	var candidates: Array[Vector2i] = []
	for c in reachable:
		var t := _tile_at(c)
		if t == "." or t == "=" or t == ",":
			if c.distance_to(spawn_pos) >= 10.0:
				candidates.append(c)
	candidates.shuffle()
	var used: Array[Vector2i] = []
	for def in BOSS_DEFS:
		var picked := Vector2i(-1, -1)
		for c in candidates:
			var too_close := false
			for u in used:
				if c.distance_to(u) < 8.0:
					too_close = true
					break
			if too_close:
				continue
			if c.distance_to(spawn_pos) < 10.0:
				continue
			picked = c
			break
		if picked.x < 0 and not candidates.is_empty():
			picked = candidates[0]
		if picked.x >= 0:
			used.append(picked)
			candidates.erase(picked)
			# Dégage la case du boss.
			if _tile_at(picked) == "#":
				_set_tile(picked, ".")
			enemies.append({
				"enemy_id": def.enemy_id,
				"label": def.label,
				"cell": picked,
				"alive": true,
			})


func _reachable_cells(from: Vector2i, include_shrine: bool) -> Array[Vector2i]:
	var seen := {}
	var queue: Array[Vector2i] = []
	if not _in_bounds(from):
		return []
	seen[from] = true
	queue.append(from)
	var head := 0
	while head < queue.size():
		var cur: Vector2i = queue[head]
		head += 1
		for d: Vector2i in [Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT]:
			var nxt: Vector2i = cur + d
			if seen.has(nxt) or not _in_bounds(nxt):
				continue
			var t := _tile_at(nxt)
			var blocked := BLOCKED.has(t)
			if t == "S" and include_shrine:
				blocked = false
			if blocked:
				continue
			seen[nxt] = true
			queue.append(nxt)
	var out: Array[Vector2i] = []
	out.assign(seen.keys())
	return out


func _validate_map() -> bool:
	if not _is_walkable_for_spawn(spawn_pos):
		return false
	var reachable := _reachable_cells(spawn_pos, true)
	var reach_set := {}
	for c in reachable:
		reach_set[c] = true
	# Sanctuaire atteignable.
	var shrine_ok := false
	for y in MAP_H:
		for x in MAP_W:
			if _tile_at(Vector2i(x, y)) == "S" and reach_set.has(Vector2i(x, y)):
				shrine_ok = true
	if not shrine_ok:
		return false
	for e in enemies:
		if not reach_set.has(e.cell):
			return false
	# Assez d'herbes hautes pour les rencontres aléatoires.
	var grass_count := 0
	for y in MAP_H:
		for x in MAP_W:
			if _tile_at(Vector2i(x, y)) == ",":
				grass_count += 1
	return grass_count >= 40


func _is_blocked(cell: Vector2i) -> bool:
	if cell.x < 0 or cell.y < 0 or cell.x >= MAP_W or cell.y >= MAP_H:
		return true
	var kind := _tile_at(cell)
	if kind == "S":
		return not shrine_open
	return BLOCKED.has(kind)


func _enemy_at(cell: Vector2i) -> int:
	for i in enemies.size():
		if bool(enemies[i].alive) and enemies[i].cell == cell:
			return i
	return -1


func _cell_center(cell: Vector2i) -> Vector2:
	return Vector2((float(cell.x) + 0.5) * TILE, (float(cell.y) + 0.5) * TILE)


# ---------------------------------------------------------------- déplacement

func try_step(dir: Vector2i) -> void:
	if dir == Vector2i.ZERO or moving or battle_active:
		return
	if intro_overlay != null and intro_overlay.visible and intro_overlay.modulate.a > 0.5:
		return
	if update_panel != null and ((update_panel.has_method("blocks_gameplay") and update_panel.blocks_gameplay()) or (not update_panel.has_method("blocks_gameplay") and update_panel.is_open())):
		return
	if ending_overlay != null and ending_overlay.visible:
		return

	hero.set_facing(dir)
	var target := grid_pos + dir
	var enemy_index := _enemy_at(target)
	if enemy_index >= 0:
		_start_battle(enemy_index)
		return
	if _is_blocked(target):
		_play_sfx("ui_move", 0.7, -16.0)
		return

	moving = true
	grid_pos = target
	var tween := create_tween()
	tween.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	tween.tween_property(hero, "position", _cell_center(grid_pos), 0.16)
	tween.tween_callback(_on_step_finished)
	_play_sfx("ui_move", 1.35, -22.0)


func _on_step_finished() -> void:
	moving = false
	_maybe_show_ending()
	if battle_active or (ending_overlay != null and ending_overlay.visible):
		return
	_maybe_trigger_random_encounter()


func _maybe_trigger_random_encounter() -> void:
	if battle_active or shrine_open and _tile_at(grid_pos) == "S":
		return
	if _tile_at(grid_pos) != ",":
		# Hors herbes hautes, la tension retombe doucement.
		encounter_steps = maxi(encounter_steps - 1, 0)
		return
	encounter_steps += 1
	if encounter_steps < 4:
		return
	if encounter_steps < next_random_encounter and rng.randf() > 0.08:
		return
	# Rencontre !
	_start_random_encounter()


func _start_random_encounter() -> void:
	if battle_active:
		return
	encounter_steps = 0
	next_random_encounter = rng.randi_range(7, 16)
	var enemy_id: String = ENCOUNTER_IDS[rng.randi_range(0, ENCOUNTER_IDS.size() - 1)]
	_set_hint("Un monstre surgit des hautes herbes !")
	_start_battle(-1, [enemy_id])


func _build_hero() -> void:
	hero = Hero.new()
	hero.z_index = 3
	add_child(hero)
	hero.position = _cell_center(grid_pos)


func _build_camera() -> void:
	camera = Camera2D.new()
	camera.position_smoothing_enabled = true
	camera.position_smoothing_speed = 6.0
	camera.limit_left = 0
	camera.limit_top = 0
	camera.limit_right = MAP_W * TILE
	camera.limit_bottom = MAP_H * TILE
	hero.add_child(camera)
	camera.make_current()


# ---------------------------------------------------------------- combat

func _start_battle(enemy_index: int, forced_ids: Array = []) -> void:
	if battle_active:
		return
	var encounter_ids: Array = forced_ids.duplicate()
	if enemy_index >= 0 and enemy_index < enemies.size():
		if not bool(enemies[enemy_index].alive):
			return
		encounter_ids = [str(enemies[enemy_index].enemy_id)]
	elif encounter_ids.is_empty():
		return

	battle_active = true
	touch_dir = Vector2i.ZERO
	_play_sfx("ui_confirm", 0.9, -10.0)

	battle_layer = CanvasLayer.new()
	battle_layer.layer = 5
	add_child(battle_layer)

	battle = BattleScene.instantiate()
	battle.encounter_ids = encounter_ids
	battle.return_to_map = true
	battle.start_immediately = true
	battle_layer.add_child(battle)
	battle.battle_closed.connect(_on_battle_closed.bind(enemy_index))


func _on_battle_closed(status: String, enemy_index: int) -> void:
	if battle_layer != null:
		battle_layer.queue_free()
	battle_layer = null
	battle = null
	battle_active = false

	if enemy_index >= 0 and enemy_index < enemies.size():
		if status == "victory":
			enemies[enemy_index]["alive"] = false
			queue_redraw()
			_refresh_status()
			if _guardians_left() > 0:
				_set_hint("Le gardien se dissipe dans la brume.")
		elif status == "defeat":
			grid_pos = spawn_pos
			hero.position = _cell_center(grid_pos)
			_set_hint("Kael reprend ses esprits au point de départ. Le gardien rôde encore.")
		else:
			_set_hint("Kael reprend son souffle avant de poursuivre.")
	else:
		# Rencontre aléatoire.
		if status == "victory":
			_set_hint("La voie est libre. Reste vigilant dans les hautes herbes.")
		elif status == "defeat":
			grid_pos = spawn_pos
			hero.position = _cell_center(grid_pos)
			_set_hint("Kael se relève au point de départ, meurtri mais déterminé.")
		elif status == "fled":
			_set_hint("Kael a pris la fuite. Les hautes herbes restent dangereuses.")
		else:
			_set_hint("Kael reprend sa route.")


# ---------------------------------------------------------------- HUD

func _make_theme() -> Theme:
	var app_theme := Theme.new()
	app_theme.default_font = REGULAR_FONT
	app_theme.default_font_size = 15

	var normal := UiStyle.panel(Color(0.035, 0.045, 0.072, 0.92), UiStyle.BORDER, 8, 1)
	normal.content_margin_left = 16
	normal.content_margin_right = 16
	normal.content_margin_top = 9
	normal.content_margin_bottom = 9
	var hover := UiStyle.panel(Color(0.07, 0.085, 0.12, 0.96), UiStyle.GOLD, 8, 1)
	var pressed := UiStyle.panel(Color(0.11, 0.09, 0.06, 0.98), UiStyle.GOLD_BRIGHT, 8, 1)

	app_theme.set_stylebox("normal", "Button", normal)
	app_theme.set_stylebox("hover", "Button", hover)
	app_theme.set_stylebox("pressed", "Button", pressed)
	app_theme.set_stylebox("focus", "Button", UiStyle.focus_ring())
	app_theme.set_font("font", "Button", BOLD_FONT)
	app_theme.set_font_size("font_size", "Button", 15)
	app_theme.set_color("font_color", "Button", UiStyle.INK)
	app_theme.set_color("font_hover_color", "Button", UiStyle.GOLD_BRIGHT)
	app_theme.set_color("font_pressed_color", "Button", UiStyle.VOID)
	app_theme.set_color("font_focus_color", "Button", UiStyle.GOLD_BRIGHT)
	return app_theme


func _label(text: String, size: int, color: Color) -> Label:
	var label := Label.new()
	label.text = text
	label.add_theme_font_size_override("font_size", size)
	label.add_theme_color_override("font_color", color)
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return label


func _build_hud() -> void:
	hud_layer = CanvasLayer.new()
	hud_layer.layer = 2
	add_child(hud_layer)

	var vignette := TextureRect.new()
	var gradient := Gradient.new()
	gradient.colors = PackedColorArray([Color(0, 0, 0, 0), Color(0.008, 0.012, 0.024, 0.45)])
	gradient.offsets = PackedFloat32Array([0.5, 1.0])
	var texture := GradientTexture2D.new()
	texture.gradient = gradient
	texture.fill = GradientTexture2D.FILL_RADIAL
	texture.fill_from = Vector2(0.5, 0.5)
	texture.fill_to = Vector2(0.5, 1.0)
	texture.width = 320
	texture.height = 320
	vignette.texture = texture
	vignette.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	vignette.stretch_mode = TextureRect.STRETCH_SCALE
	vignette.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hud_layer.add_child(vignette)
	vignette.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var plate := PanelContainer.new()
	var plate_style := UiStyle.panel(Color(0.03, 0.04, 0.065, 0.9), UiStyle.BORDER, 10, 1)
	plate_style.content_margin_left = 18
	plate_style.content_margin_right = 18
	plate_style.content_margin_top = 10
	plate_style.content_margin_bottom = 10
	plate.add_theme_stylebox_override("panel", plate_style)
	plate.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hud_layer.add_child(plate)
	plate.position = Vector2(24, 20)

	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 2)
	column.mouse_filter = Control.MOUSE_FILTER_IGNORE
	plate.add_child(column)

	var title := _label("AUBE FRACTURÉE", 19, UiStyle.INK)
	title.add_theme_font_override("font", BOLD_FONT)
	column.add_child(title)
	column.add_child(_label("MONDE DE LA CLAIRIÈRE", 9, UiStyle.GOLD))
	status_label = _label("GARDIENS %d / %d" % [_guardians_left(), enemies.size()], 10, UiStyle.MUTED)
	column.add_child(status_label)
	build_label = _label(_format_build_line(UpdateService.read_build_info()), 9, UiStyle.DIM)
	column.add_child(build_label)

	hint_label = _label(DEFAULT_HINT, 12, UiStyle.MUTED)
	hint_label.add_theme_color_override("font_outline_color", Color(0.01, 0.01, 0.02, 0.95))
	hint_label.add_theme_constant_override("outline_size", 4)
	hint_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hud_layer.add_child(hint_label)
	hint_label.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	hint_label.offset_left = 24
	hint_label.offset_right = -24
	hint_label.offset_top = -50
	hint_label.offset_bottom = -18

	_build_dpad()


func _build_dpad() -> void:
	if not (DisplayServer.is_touchscreen_available() or OS.has_feature("mobile") or OS.has_feature("android") or OS.has_feature("web")):
		return

	dpad = Control.new()
	dpad.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hud_layer.add_child(dpad)
	dpad.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	dpad.position = Vector2(24, -320)
	dpad.size = Vector2(228, 228)

	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 8)
	grid.add_theme_constant_override("v_separation", 8)
	grid.mouse_filter = Control.MOUSE_FILTER_IGNORE
	dpad.add_child(grid)
	grid.position = Vector2.ZERO

	var app_theme := _make_theme()
	var slots := [
		"", "▲", "",
		"◀", "", "▶",
		"", "▼", ""
	]
	var dirs := [
		Vector2i.ZERO, Vector2i(0, -1), Vector2i.ZERO,
		Vector2i(-1, 0), Vector2i.ZERO, Vector2i(1, 0),
		Vector2i.ZERO, Vector2i(0, 1), Vector2i.ZERO
	]
	for i in slots.size():
		var dir: Vector2i = dirs[i]
		if dir == Vector2i.ZERO:
			var spacer := Control.new()
			spacer.custom_minimum_size = Vector2(70, 70)
			spacer.mouse_filter = Control.MOUSE_FILTER_IGNORE
			grid.add_child(spacer)
			continue
		var button := Button.new()
		button.text = slots[i]
		button.custom_minimum_size = Vector2(70, 70)
		button.theme = app_theme
		button.focus_mode = Control.FOCUS_NONE
		button.add_theme_font_size_override("font_size", 26)
		button.modulate = Color(1, 1, 1, 0.8)
		button.button_down.connect(_on_dpad_down.bind(dir))
		button.button_up.connect(_on_dpad_up.bind(dir))
		grid.add_child(button)


func _on_dpad_down(dir: Vector2i) -> void:
	touch_dir = dir
	try_step(dir)


func _on_dpad_up(dir: Vector2i) -> void:
	if touch_dir == dir:
		touch_dir = Vector2i.ZERO


func _build_intro() -> void:
	hud_layer.visible = false
	intro_overlay = Control.new()
	intro_overlay.mouse_filter = Control.MOUSE_FILTER_STOP
	var overlay_theme := _make_theme()
	overlay_theme.set_font_size("font_size", "Button", 18)
	intro_overlay.theme = overlay_theme
	hud_layer.add_child(intro_overlay)
	intro_overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var shade := ColorRect.new()
	shade.color = Color(0.01, 0.015, 0.03, 0.72)
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	intro_overlay.add_child(shade)
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var center := CenterContainer.new()
	center.mouse_filter = Control.MOUSE_FILTER_IGNORE
	intro_overlay.add_child(center)
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var panel := PanelContainer.new()
	panel.custom_minimum_size = Vector2(620, 0)
	var panel_style := UiStyle.panel(Color(0.04, 0.048, 0.072, 0.95), UiStyle.BORDER, 12, 1)
	panel_style.content_margin_left = 34
	panel_style.content_margin_right = 34
	panel_style.content_margin_top = 28
	panel_style.content_margin_bottom = 28
	panel.add_theme_stylebox_override("panel", panel_style)
	center.add_child(panel)

	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 14)
	panel.add_child(box)

	var eyebrow := _label("PROLOGUE", 11, UiStyle.GOLD)
	eyebrow.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(eyebrow)

	var title := _label("LA CLAIRIÈRE DES MURMURES", 30, UiStyle.INK)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_override("font", BOLD_FONT)
	box.add_child(title)

	var body := _label(
		"Kael s'éveille aux portes d'une terre qui change à chaque passage.\n\n" +
		"Trois gardiens corrompus hantent ces contrées. Les hautes herbes bruissent de créatures sauvages : chaque pas peut déclencher une rencontre.\n\n" +
		"Terrasse les trois gardiens, puis rejoins le sanctuaire pour briser la malédiction.",
		15,
		UiStyle.MUTED
	)
	body.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	box.add_child(body)

	var prompt := _label("Avance prudemment. Les chemins sont sûrs, les hautes herbes non.", 12, UiStyle.DIM)
	prompt.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	prompt.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	box.add_child(prompt)

	var actions := HBoxContainer.new()
	actions.alignment = BoxContainer.ALIGNMENT_CENTER
	box.add_child(actions)
	start_button = Button.new()
	start_button.text = "PARTIR"
	start_button.custom_minimum_size = Vector2(180, 44)
	start_button.pressed.connect(_begin_journey)
	actions.add_child(start_button)

	hud_layer.visible = true


func _begin_journey() -> void:
	if intro_overlay == null:
		return
	_play_sfx("ui_confirm", 1.0, -10.0)
	var tween := create_tween()
	tween.tween_property(intro_overlay, "modulate:a", 0.0, 0.35)
	tween.tween_callback(func() -> void:
		intro_overlay.visible = false
		intro_overlay.modulate.a = 1.0
	)


func _build_ending() -> void:
	ending_overlay = Control.new()
	ending_overlay.visible = false
	ending_overlay.mouse_filter = Control.MOUSE_FILTER_STOP
	var overlay_theme := _make_theme()
	overlay_theme.set_font_size("font_size", "Button", 17)
	ending_overlay.theme = overlay_theme
	hud_layer.add_child(ending_overlay)
	ending_overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var shade := ColorRect.new()
	shade.color = Color(0.03, 0.04, 0.07, 0.66)
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ending_overlay.add_child(shade)
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var center := CenterContainer.new()
	center.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ending_overlay.add_child(center)
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var panel := PanelContainer.new()
	panel.custom_minimum_size = Vector2(580, 0)
	var panel_style := UiStyle.panel(Color(0.04, 0.048, 0.072, 0.95), UiStyle.GOLD, 12, 1)
	panel_style.content_margin_left = 34
	panel_style.content_margin_right = 34
	panel_style.content_margin_top = 28
	panel_style.content_margin_bottom = 28
	panel.add_theme_stylebox_override("panel", panel_style)
	center.add_child(panel)

	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 14)
	panel.add_child(box)

	var eyebrow := _label("ÉPILOGUE", 11, UiStyle.GOLD)
	eyebrow.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(eyebrow)

	ending_title = _label("L'AUBE SE LÈVE", 30, UiStyle.INK)
	ending_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	ending_title.add_theme_font_override("font", BOLD_FONT)
	box.add_child(ending_title)

	var body := _label(
		"Le cristal du sanctuaire s'embrase. La corruption se retire des arbres, des pierres et du vent.\n\n" +
		"Kael a tenu sa promesse. La clairière respire enfin.",
		15,
		UiStyle.MUTED
	)
	body.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	box.add_child(body)

	var actions := HBoxContainer.new()
	actions.alignment = BoxContainer.ALIGNMENT_CENTER
	actions.add_theme_constant_override("separation", 12)
	box.add_child(actions)

	ending_replay_button = Button.new()
	ending_replay_button.text = "REJOUER"
	ending_replay_button.custom_minimum_size = Vector2(160, 42)
	ending_replay_button.pressed.connect(_restart_overworld)
	actions.add_child(ending_replay_button)

	ending_quit_button = Button.new()
	ending_quit_button.text = "QUITTER"
	ending_quit_button.custom_minimum_size = Vector2(160, 42)
	ending_quit_button.pressed.connect(func() -> void: get_tree().quit())
	actions.add_child(ending_quit_button)


# ---------------------------------------------------------------- mise à jour

func _build_updater() -> void:
	update_button = Button.new()
	update_button.text = "MAJ"
	update_button.custom_minimum_size = Vector2(82, 36)
	update_button.theme = _make_theme()
	update_button.add_theme_font_size_override("font_size", 13)
	update_button.focus_mode = Control.FOCUS_NONE
	update_button.pressed.connect(_on_update_pressed)
	hud_layer.add_child(update_button)
	update_button.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	update_button.offset_left = -106
	update_button.offset_right = -24
	update_button.offset_top = 20
	update_button.offset_bottom = 56

	updater = UpdateService.new()
	updater.add_to_group("deepai_update_service")
	add_child(updater)
	updater.check_finished.connect(_on_update_checked)
	updater.download_progress.connect(_on_download_progress)
	updater.download_finished.connect(_on_download_finished)

	update_panel = UpdatePanel.new()
	update_panel.theme = _make_theme()
	update_panel.check_requested.connect(_on_update_check_requested)
	update_panel.download_requested.connect(_on_update_download_requested)
	update_panel.apk_requested.connect(_on_update_apk_requested)
	update_panel.quit_requested.connect(_on_update_quit_requested)
	update_panel.panel_closed.connect(func() -> void: _set_hint(DEFAULT_HINT))
	hud_layer.add_child(update_panel)

	if updater.has_pending_restart():
		var pending := updater.pending_info()
		var pending_build := int(pending.get("build", 0))
		var pending_msg := str(pending.get("message", ""))
		download_ready = true
		remote_manifest = pending
		update_button.text = "MAJ " + str(pending_build)
		_set_hint("Mise à jour prête. Ouvre MAJ pour fermer et appliquer.")
		# L'utilisateur peut ouvrir le panel pour redémarrer.
	else:
		updater.check()


func _format_build_line(info: Dictionary) -> String:
	var build := int(info.get("build", 0))
	var sha := str(info.get("sha", "dev"))
	if sha.length() > 7:
		sha = sha.substr(0, 7)
	return "BUILD %d · %s" % [build, sha.to_upper()]


func _installed_line() -> String:
	return _format_build_line(UpdateService.read_build_info())


func _on_update_pressed() -> void:
	_play_sfx("ui_confirm", 1.0, -10.0)
	if download_ready:
		var pinfo := updater.pending_info() if updater != null else {}
		var b := int(pinfo.get("build", remote_manifest.get("build", 0)))
		var msg := str(pinfo.get("message", remote_manifest.get("message", "")))
		update_panel.show_ready(b, msg, _installed_line())
		return
	if remote_manifest.is_empty():
		update_panel.show_checking(_installed_line())
		if updater != null:
			updater.check()
		return
	update_panel.show_available(remote_manifest, _installed_line(), UpdateService.pck_compatible(remote_manifest))


func _on_update_check_requested() -> void:
	_play_sfx("ui_confirm", 1.0, -10.0)
	update_panel.show_checking(_installed_line())
	if updater != null:
		updater.check()


func _on_update_checked(result: Dictionary) -> void:
	if not bool(result.get("ok", false)):
		if update_panel != null and update_panel.is_open():
			update_panel.show_check_error(str(result.get("error", "Vérification impossible.")), _installed_line())
		return
	var remote: Dictionary = result.get("manifest", {})
	var available := bool(result.get("available", false))
	if not available:
		if update_panel != null and update_panel.is_open():
			update_panel.show_up_to_date(int(result.get("local_build", 0)), str(UpdateService.read_build_info().get("sha", "")), _installed_line())
		_set_hint("Aucune mise à jour disponible.")
		return
	remote_manifest = remote
	if update_button != null:
		update_button.text = "MAJ " + str(int(remote.get("build", 0)))
	if update_panel != null and update_panel.is_open():
		update_panel.show_available(remote, _installed_line(), UpdateService.pck_compatible(remote))
	_set_hint("Mise à jour disponible : build %d." % int(remote.get("build", 0)))


func _on_update_download_requested() -> void:
	_play_sfx("ui_confirm", 1.0, -10.0)
	if updater == null or remote_manifest.is_empty():
		return
	update_panel.show_downloading(remote_manifest, _installed_line())
	updater.download(remote_manifest)


func _on_download_progress(received: int, total: int) -> void:
	if update_panel != null and update_panel.is_open():
		update_panel.set_download_progress(received, total)


func _on_download_finished(success: bool, message: String) -> void:
	if not success:
		download_ready = false
		if update_panel != null and update_panel.is_open():
			update_panel.show_download_error(message)
		_set_hint("Échec du téléchargement de la mise à jour.")
		return
	download_ready = true
	var b := int(remote_manifest.get("build", updater.pending_build() if updater != null else 0))
	var msg := str(remote_manifest.get("message", ""))
	if update_panel != null and update_panel.is_open():
		update_panel.show_ready(b, msg, _installed_line())
	_set_hint("Mise à jour prête. Ouvre MAJ pour fermer et appliquer.")


func _on_update_apk_requested() -> void:
	_play_sfx("ui_confirm", 1.0, -10.0)
	var url := UpdateService.APK_URL
	if not remote_manifest.is_empty():
		url = str(remote_manifest.get("apk_url", url))
	OS.shell_open(url)


func _on_update_quit_requested() -> void:
	_play_sfx("ui_confirm", 1.0, -10.0)
	get_tree().quit()


func _confirm_pack_boot() -> void:
	var boot := get_node_or_null("/root/UpdateBootstrap")
	if boot == null or not boot.has_method("was_applied") or not boot.was_applied():
		return
	var timer := get_tree().create_timer(5.0)
	timer.timeout.connect(func() -> void:
		var node := get_node_or_null("/root/UpdateBootstrap")
		if node != null and node.has_method("confirm_boot"):
			node.confirm_boot()
	)


# ---------------------------------------------------------------- audio

func _build_audio() -> void:
	step_player = AudioStreamPlayer.new()
	step_player.volume_db = -24.0
	step_player.max_polyphony = 3
	add_child(step_player)

	_load_sfx("ui_move", "res://audio/ui_move.wav")
	_load_sfx("ui_confirm", "res://audio/ui_confirm.wav")


func _load_sfx(key: String, path: String) -> void:
	if ResourceLoader.exists(path):
		sfx[key] = load(path)


func _play_sfx(key: String, pitch: float = 1.0, volume: float = -10.0) -> void:
	if muted or not sfx.has(key):
		return
	var player := AudioStreamPlayer.new()
	player.stream = sfx[key]
	player.pitch_scale = pitch
	player.volume_db = volume
	add_child(player)
	player.finished.connect(player.queue_free)
	player.play()


# ---------------------------------------------------------------- état

func _guardians_left() -> int:
	var left := 0
	for entry in enemies:
		if bool(entry.alive):
			left += 1
	return left


func _refresh_status() -> void:
	var left := _guardians_left()
	status_label.text = "GARDIENS %d / %d" % [left, enemies.size()]
	if left <= 0 and not shrine_open:
		shrine_open = true
		_set_hint("Le sanctuaire s'est éveillé. Avance vers le cristal.")
		queue_redraw()
	elif left > 0 and not shrine_open:
		_set_hint(DEFAULT_HINT)


func _set_hint(text: String) -> void:
	if hint_label != null:
		hint_label.text = text


func _maybe_show_ending() -> void:
	if ending_shown or not shrine_open:
		return
	if _tile_at(grid_pos) != "S":
		return
	ending_shown = true
	touch_dir = Vector2i.ZERO
	ending_overlay.visible = true
	ending_overlay.modulate.a = 0.0
	var tween := create_tween()
	tween.tween_property(ending_overlay, "modulate:a", 1.0, 0.45)


func _restart_overworld() -> void:
	ending_shown = false
	ending_overlay.visible = false
	shrine_open = false
	battle_active = false
	moving = false
	touch_dir = Vector2i.ZERO
	map_seed = -1
	_build_map()
	hero.position = _cell_center(grid_pos)
	hero.set_facing(Vector2i.DOWN)
	status_label.text = "GARDIENS %d / %d" % [_guardians_left(), enemies.size()]
	_set_hint(DEFAULT_HINT)
	queue_redraw()


# ---------------------------------------------------------------- rendu

func _draw() -> void:
	for y in MAP_H:
		for x in MAP_W:
			_draw_tile(Vector2i(x, y))
	_draw_shrine_glow()
	_draw_enemies()


func _hash01(cell: Vector2i) -> float:
	var n := sin(float(cell.x) * 127.1 + float(cell.y) * 311.7) * 43758.5453
	return n - floor(n)


func _draw_tile(cell: Vector2i) -> void:
	var kind := _tile_at(cell)
	var origin := Vector2(cell.x * TILE, cell.y * TILE)
	var rect := Rect2(origin, Vector2(TILE, TILE))
	var r := _hash01(cell)

	if kind == "^":
		draw_rect(rect, COL_MOUNTAIN_DARK)
		var peak := origin + Vector2(16, 4)
		var base_l := origin + Vector2(2, 30)
		var base_r := origin + Vector2(30, 30)
		draw_colored_polygon(PackedVector2Array([base_l, peak, base_r]), COL_MOUNTAIN if r > 0.5 else COL_MOUNTAIN_DARK)
		draw_polyline(PackedVector2Array([base_l, peak, base_r]), Color(0.75, 0.73, 0.68, 0.35), 1.0)
		draw_colored_polygon(PackedVector2Array([peak, origin + Vector2(10, 14), origin + Vector2(22, 14)]), Color(0.82, 0.84, 0.86, 0.45))
		return

	if kind == "=":
		draw_rect(rect, COL_PATH if r > 0.5 else COL_PATH_DARK)
		if r > 0.72:
			draw_circle(origin + Vector2(8 + r * 10, 10 + r * 8), 1.8, Color(0.26, 0.23, 0.18, 0.35))
		if r < 0.2:
			draw_circle(origin + Vector2(20, 20), 1.4, Color(0.26, 0.23, 0.18, 0.3))
		return

	if kind == "~":
		draw_rect(rect, COL_WATER if r > 0.45 else COL_WATER_DEEP)
		var wave_y := origin.y + 10.0 + r * 12.0
		draw_line(Vector2(origin.x + 3, wave_y), Vector2(origin.x + 14, wave_y - 2), Color(0.47, 0.64, 0.78, 0.22), 1.4)
		draw_line(Vector2(origin.x + 17, wave_y + 5), Vector2(origin.x + 28, wave_y + 3), Color(0.47, 0.64, 0.78, 0.18), 1.4)
		return

	if kind == "#":
		draw_rect(rect, COL_GRASS_DARK)
		draw_rect(Rect2(origin.x + 13, origin.y + 17, 6, 12), COL_TRUNK)
		var radius := 11.0 + r * 3.0
		draw_circle(origin + Vector2(16, 12), radius, COL_CANOPY_DARK)
		draw_circle(origin + Vector2(20.5 - r * 2.5, 16.5), radius * 0.64, COL_CANOPY)
		draw_circle(origin + Vector2(16 - r * 2.0, 9.5), radius * 0.58, COL_CANOPY)
		return

	if kind == "S":
		draw_rect(rect, COL_STONE if r > 0.3 else COL_STONE_DARK)
		draw_line(origin + Vector2(0, 0), origin + Vector2(TILE, 0), Color(0.28, 0.28, 0.26, 0.9), 1.0)
		draw_line(origin + Vector2(0, 0), origin + Vector2(0, TILE), Color(0.28, 0.28, 0.26, 0.9), 1.0)
		if r > 0.75:
			draw_circle(origin + Vector2(16, 16), 2.0, Color(0.72, 0.66, 0.5, 0.5))
		return

	if kind == ",":
		draw_rect(rect, COL_TALL_GRASS)
		for i in 5:
			var bx := origin.x + 3.0 + i * 5.5 + r * 3.0
			var by := origin.y + 28.0 - (i % 2) * 3.0
			var sway := sin(float(cell.x + i) * 0.7 + float(cell.y) * 0.3) * 2.0
			draw_line(Vector2(bx, by), Vector2(bx + sway, by - 14.0 - r * 4.0), COL_TALL_GRASS_BLADE, 2.0)
			draw_line(Vector2(bx + 2.0, by), Vector2(bx + 2.5 + sway, by - 10.0), Color(0.28, 0.52, 0.32, 0.9), 1.5)
		return

	# Herbe normale.
	draw_rect(rect, COL_GRASS)
	if r < 0.24:
		draw_rect(rect, Color(0, 0, 0, 0.05))
	var jitter := Vector2((r - 0.5) * 9.0, (fposmod(r * 7.0, 1.0) - 0.5) * 7.0)
	if r > 0.46:
		draw_line(
			origin + jitter + Vector2(10, 22),
			origin + jitter + Vector2(12, 16),
			Color(0.24, 0.41, 0.28, 0.85),
			1.6
		)
	if r > 0.78:
		draw_line(
			origin + jitter + Vector2(19, 24),
			origin + jitter + Vector2(18, 18),
			Color(0.24, 0.41, 0.28, 0.75),
			1.6
		)
	if r < 0.06:
		draw_circle(origin + Vector2(16, 16), 2.4, Color(0.78, 0.7, 0.46, 0.55))
	elif r > 0.93:
		draw_circle(origin + Vector2(20, 12), 1.7, Color(0.6, 0.7, 0.9, 0.45))


func _draw_shrine_glow() -> void:
	var center := _shrine_center()
	if center == Vector2.ZERO:
		return
	var awake := shrine_open
	draw_circle(center, 88.0 if awake else 74.0, Color(0.72, 0.82, 0.95, 0.09 if awake else 0.04))
	draw_circle(center, 52.0, Color(0.8, 0.88, 1.0, 0.12 if awake else 0.05))
	draw_circle(center, 26.0, Color(0.9, 0.94, 1.0, 0.2 if awake else 0.08))
	if awake:
		for i in 6:
			var angle := TAU * float(i) / 6.0 + 0.2
			var from := center + Vector2(cos(angle), sin(angle)) * 22.0
			var to := center + Vector2(cos(angle), sin(angle)) * 62.0
			draw_line(from, to, Color(0.97, 0.91, 0.7, 0.22), 2.0)
	var crystal := PackedVector2Array([
		center + Vector2(0, -18), center + Vector2(9, 0),
		center + Vector2(0, 20), center + Vector2(-9, 0)
	])
	draw_colored_polygon(
		crystal,
		Color(1.0, 0.93, 0.72, 0.92) if awake else Color(0.76, 0.9, 1.0, 0.78)
	)
	draw_polyline(
		PackedVector2Array([
			center + Vector2(0, -18), center + Vector2(9, 0),
			center + Vector2(0, 20), center + Vector2(-9, 0),
			center + Vector2(0, -18)
		]),
		Color(1.0, 0.97, 0.86, 0.95) if awake else Color(0.95, 0.99, 1.0, 0.9),
		1.4
	)


func _shrine_center() -> Vector2:
	var sum := Vector2.ZERO
	var count := 0
	for y in MAP_H:
		for x in MAP_W:
			if _tile_at(Vector2i(x, y)) == "S":
				sum += _cell_center(Vector2i(x, y))
				count += 1
	if count == 0:
		return Vector2.ZERO
	return sum / float(count)


func _draw_enemies() -> void:
	for entry in enemies:
		if not bool(entry.alive):
			continue
		var center: Vector2 = _cell_center(entry.cell) + Vector2(0, -8)
		draw_circle(center, 18.0, Color(0.55, 0.2, 0.35, 0.14))
		draw_circle(center, 12.0, Color(0.1, 0.07, 0.13, 0.95))
		draw_circle(center, 9.5, Color(0.22, 0.14, 0.28, 1.0))
		draw_circle(center + Vector2(-3.4, -2.0), 1.9, Color(0.95, 0.55, 0.5, 0.95))
		draw_circle(center + Vector2(3.4, -2.0), 1.9, Color(0.95, 0.55, 0.5, 0.95))
		draw_circle(center + Vector2(0, 6.0), 6.0, Color(0.16, 0.1, 0.2, 0.85))
		draw_string(
			BOLD_FONT,
			center + Vector2(-60, 30),
			str(entry.label),
			HORIZONTAL_ALIGNMENT_CENTER,
			120,
			10,
			Color(0.85, 0.78, 0.66, 0.9)
		)
