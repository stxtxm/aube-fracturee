extends Node2D

## Rendu d'une carte en tuiles (TileMapLayer GPU), shaders vent/eau légers,
## particules d'ambiance. Ne connaît rien du gameplay : voir world.gd.

const TILE := 32
## Rangées dessinées au-delà du haut et du bas, là où la caméra dépasse (world.gd › _frame_camera).
const OVERSCAN := 6

enum Tile { GRASS, TALL, PATH, WATER, TREE, FLOWER, WALL, ROOF, DOOR, SIGN, SAND }

## Un jeu de tuiles par quartier : <thème>.png et <thème>_trees.png.
const TILESET_PATH := "res://assets/tilesets/%s.png"
const DEFAULT_LIGHTS := ["#ffd16b"]

const WATER_FRAG_SHADER := """
shader_type canvas_item;

uniform float frame_step_v = 0.11111111;
uniform float speed = 1.65;

void fragment() {
	float phase = TIME * speed;
	float f0 = floor(mod(phase, 3.0));
	float f1 = mod(f0 + 1.0, 3.0);
	float blend = smoothstep(0.15, 0.85, fract(phase));
	vec4 c0 = texture(TEXTURE, UV + vec2(0.0, f0 * frame_step_v));
	vec4 c1 = texture(TEXTURE, UV + vec2(0.0, f1 * frame_step_v));
	vec4 col = mix(c0, c1, blend);
	float lum = dot(col.rgb, vec3(0.299, 0.587, 0.114));
	float shimmer = step(0.78, lum) * (0.5 + 0.5 * sin(TIME * 3.4 + UV.x * 140.0 + UV.y * 85.0));
	col.rgb += vec3(0.10, 0.09, 0.04) * shimmer;
	COLOR = col;
}
"""

const SWAY_SHADER_CODE := """
shader_type canvas_item;

uniform float amplitude = 1.4;
uniform float speed = 2.1;

void vertex() {
	// Ondulation douce basée sur la position monde du sommet
	float wave = sin(TIME * speed + VERTEX.x * 0.08 + VERTEX.y * 0.05);
	VERTEX.x += wave * amplitude;
}
"""

var tiles: Array = []
## Données de la carte : tileset, lights, motes, steam, butterflies (docs/CONTENT.md).
var data: Dictionary = {}
var map_width := 0
var map_height := 0

var _tileset_tex: Texture2D
var _trees_tex: Texture2D
var _ground_layer: TileMapLayer
var _water_layer: TileMapLayer
var _tall_grass_layer: TileMapLayer
var _tree_base_layer: TileMapLayer
var _tree_top_layer: TileMapLayer
var _building_top_layer: TileMapLayer

var _rustle_pool: Array[CPUParticles2D] = []
var _rustle_index := 0
var _motes: CPUParticles2D
var _glow_nodes: Array[Sprite2D] = []
var _glow_time := 0.0
var _glow_tex: GradientTexture2D
var _glow_mat: CanvasItemMaterial
var _butterflies: Array[Dictionary] = []
var _butterfly_canvas: Node2D

static var _water_shader: Shader
static var _sway_shader: Shader


## Nom de chaque tuile (index = valeur de Tile), utilisé par la légende des cartes JSON.
const TILE_NAMES := ["grass", "tall", "path", "water", "tree", "flower", "wall", "roof", "door", "sign", "sand"]


## Convertit les lignes de caractères d'une carte en grille de tuiles via sa légende.
static func parse(rows: Array, legend: Dictionary) -> Array:
	var grid: Array = []
	for row in rows:
		var line := PackedByteArray()
		for ch in str(row):
			line.append(maxi(TILE_NAMES.find(str(legend.get(ch, "grass"))), 0))
		grid.append(line)
	return grid


static func solid(tile: int) -> bool:
	return tile == Tile.TREE or tile == Tile.WATER or tile == Tile.WALL or tile == Tile.ROOF or tile == Tile.SIGN


func setup(grid: Array, w: int, h: int, map_data: Dictionary = {}) -> void:
	tiles = grid
	data = map_data
	map_width = w
	map_height = h
	var theme := str(data.get("tileset", "souvenir"))
	_tileset_tex = load(TILESET_PATH % theme)
	_trees_tex = load(TILESET_PATH % (theme + "_trees"))
	_clear_layers()
	_build_layers()
	_populate_layers()
	_build_ambient_fx()
	set_process(true)


## Tuile d'une case ; hors de la carte, le bord se prolonge.
func tile_at(cell: Vector2i) -> int:
	var row: PackedByteArray = tiles[clampi(cell.y, 0, map_height - 1)]
	return int(row[clampi(cell.x, 0, map_width - 1)])


func trigger_grass_rustle(cell: Vector2i) -> void:
	if _rustle_pool.is_empty():
		return
	var p: CPUParticles2D = _rustle_pool[_rustle_index]
	_rustle_index = (_rustle_index + 1) % _rustle_pool.size()
	p.position = Vector2(float(cell.x) + 0.5, float(cell.y) + 0.65) * float(TILE)
	p.restart()
	p.emitting = true


func set_motes_center(world_pos: Vector2) -> void:
	if _motes != null and is_instance_valid(_motes):
		_motes.position = world_pos


func _process(delta: float) -> void:
	_glow_time += delta
	var pulse := 0.86 + 0.14 * sin(_glow_time * 2.6)
	for g: Sprite2D in _glow_nodes:
		if is_instance_valid(g):
			g.modulate.a = 0.34 * pulse
			g.scale = Vector2.ONE * (0.95 + 0.08 * pulse)
	if _butterfly_canvas != null and not _butterflies.is_empty():
		_butterfly_canvas.queue_redraw()


func _clear_layers() -> void:
	for child in get_children():
		child.queue_free()
	_rustle_pool.clear()
	_glow_nodes.clear()
	_butterflies.clear()
	_butterfly_canvas = null
	_motes = null


func _configure_layer(layer: TileMapLayer, layer_name: String, ts: TileSet, z: int) -> void:
	layer.name = layer_name
	layer.tile_set = ts
	layer.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	layer.collision_enabled = false
	layer.navigation_enabled = false
	layer.z_index = z
	add_child(layer)


func _build_layers() -> void:
	var world_ts := _create_world_tileset()
	var tree_ts := _create_tree_tileset()

	if _water_shader == null:
		_water_shader = Shader.new()
		_water_shader.code = WATER_FRAG_SHADER
	if _sway_shader == null:
		_sway_shader = Shader.new()
		_sway_shader.code = SWAY_SHADER_CODE

	_ground_layer = TileMapLayer.new()
	_configure_layer(_ground_layer, "GroundLayer", world_ts, -2)

	_water_layer = TileMapLayer.new()
	_configure_layer(_water_layer, "WaterLayer", world_ts, -1)
	var water_mat := ShaderMaterial.new()
	water_mat.shader = _water_shader
	water_mat.set_shader_parameter("frame_step_v", float(TILE) / float(_tileset_tex.get_height()))
	_water_layer.material = water_mat

	_tall_grass_layer = TileMapLayer.new()
	_configure_layer(_tall_grass_layer, "TallGrassLayer", world_ts, 0)
	var sway_mat := ShaderMaterial.new()
	sway_mat.shader = _sway_shader
	sway_mat.set_shader_parameter("amplitude", 1.1)
	sway_mat.set_shader_parameter("speed", 2.2)
	_tall_grass_layer.material = sway_mat

	_tree_base_layer = TileMapLayer.new()
	_configure_layer(_tree_base_layer, "TreeBaseLayer", tree_ts, 0)

	_tree_top_layer = TileMapLayer.new()
	_configure_layer(_tree_top_layer, "TreeTopLayer", tree_ts, 3)
	var tree_sway_mat := ShaderMaterial.new()
	tree_sway_mat.shader = _sway_shader
	# En ville les obstacles sont rigides (conteneurs, colonnes) : seuls les arbres du souvenir ondulent.
	tree_sway_mat.set_shader_parameter("amplitude", 0.75 if data.get("tileset") == "souvenir" else 0.0)
	tree_sway_mat.set_shader_parameter("speed", 1.4)
	_tree_top_layer.material = tree_sway_mat

	_building_top_layer = TileMapLayer.new()
	_configure_layer(_building_top_layer, "BuildingTopLayer", world_ts, 3)


func _create_world_tileset() -> TileSet:
	var ts := TileSet.new()
	ts.tile_size = Vector2i(TILE, TILE)
	var src := TileSetAtlasSource.new()
	src.texture = _tileset_tex
	src.texture_region_size = Vector2i(TILE, TILE)
	var cols := int(_tileset_tex.get_width() / TILE)
	var rows := int(_tileset_tex.get_height() / TILE)
	for r in rows:
		for c in cols:
			src.create_tile(Vector2i(c, r))
	ts.add_source(src, 0)
	return ts


func _create_tree_tileset() -> TileSet:
	var ts := TileSet.new()
	ts.tile_size = Vector2i(TILE, TILE)
	var src := TileSetAtlasSource.new()
	src.texture = _trees_tex
	src.texture_region_size = Vector2i(48, 28)
	var variants := maxi(1, int(_trees_tex.get_width() / 48))
	for v in variants:
		var top_coord := Vector2i(v, 0)
		var bot_coord := Vector2i(v, 1)
		src.create_tile(top_coord)
		src.create_tile(bot_coord)
		var top_data := src.get_tile_data(top_coord, 0)
		if top_data != null:
			top_data.texture_origin = Vector2i(0, 23)
		var bot_data := src.get_tile_data(bot_coord, 0)
		if bot_data != null:
			bot_data.texture_origin = Vector2i(0, -5)
	ts.add_source(src, 0)
	return ts


func _populate_layers() -> void:
	var tree_variants := maxi(1, int(_trees_tex.get_width() / 48))
	for y in range(-OVERSCAN, map_height + OVERSCAN):
		for x in map_width:
			var cell := Vector2i(x, y)
			var tile := tile_at(cell)
			var h := _hash(x, y)
			# Fond d'herbe sous les objets transparents
			var grass_coord := Vector2i(h % 4, 0)
			match tile:
				Tile.GRASS:
					_ground_layer.set_cell(cell, 0, grass_coord)
				Tile.FLOWER:
					_ground_layer.set_cell(cell, 0, Vector2i(7 + (h % 4), 0))
				Tile.TALL:
					_ground_layer.set_cell(cell, 0, Vector2i(6, 0))
					_tall_grass_layer.set_cell(cell, 0, Vector2i(h % 2, 5))
				Tile.PATH:
					var mask := _path_edge_mask(x, y)
					_ground_layer.set_cell(cell, 0, Vector2i(mask, 1))
				Tile.SAND:
					var smask := _sand_edge_mask(x, y)
					_ground_layer.set_cell(cell, 0, Vector2i(smask, 8))
				Tile.WATER:
					var wmask := _water_edge_mask(x, y)
					_water_layer.set_cell(cell, 0, Vector2i(wmask, 2))
				Tile.TREE:
					_ground_layer.set_cell(cell, 0, grass_coord)
					var variant := h % tree_variants
					# Bordure dense : alternance harmonieuse ; arbres isolés : chênes ou pins
					_tree_base_layer.set_cell(cell, 0, Vector2i(variant, 1))
					_tree_top_layer.set_cell(cell, 0, Vector2i(variant, 0))
				Tile.ROOF:
					_ground_layer.set_cell(cell, 0, grass_coord)
					var col := _roof_col(x, y)
					var is_upper_roof := tile_at(Vector2i(x, y - 1)) != Tile.ROOF
					if is_upper_roof:
						_building_top_layer.set_cell(cell, 0, Vector2i(col, 7))
					else:
						_ground_layer.set_cell(cell, 0, Vector2i(col, 6))
				Tile.WALL:
					var is_upper_wall := tile_at(Vector2i(x, y - 1)) == Tile.ROOF
					var wcol := 5 if x % 3 == 1 else 4
					_ground_layer.set_cell(cell, 0, Vector2i(wcol, 7 if is_upper_wall else 6))
					if wcol == 5 and not is_upper_wall:
						_add_glow(Vector2(x * TILE + 16, y * TILE + 14), 26.0, h)
				Tile.DOOR:
					_ground_layer.set_cell(cell, 0, Vector2i(6, 6))
					_add_glow(Vector2(x * TILE + 16, y * TILE + 12), 28.0, h)
				Tile.SIGN:
					_ground_layer.set_cell(cell, 0, Vector2i(7, 6))
				_:
					_ground_layer.set_cell(cell, 0, grass_coord)


func _path_edge_mask(x: int, y: int) -> int:
	var mask := 0
	if not _connects_path(tile_at(Vector2i(x, y - 1))):
		mask |= 1
	if not _connects_path(tile_at(Vector2i(x + 1, y))):
		mask |= 2
	if not _connects_path(tile_at(Vector2i(x, y + 1))):
		mask |= 4
	if not _connects_path(tile_at(Vector2i(x - 1, y))):
		mask |= 8
	return mask


func _connects_path(t: int) -> bool:
	return t == Tile.PATH or t == Tile.DOOR or t == Tile.SAND


func _sand_edge_mask(x: int, y: int) -> int:
	var mask := 0
	if _is_grassy(tile_at(Vector2i(x, y - 1))):
		mask |= 1
	if _is_grassy(tile_at(Vector2i(x + 1, y))):
		mask |= 2
	if _is_grassy(tile_at(Vector2i(x, y + 1))):
		mask |= 4
	if _is_grassy(tile_at(Vector2i(x - 1, y))):
		mask |= 8
	return mask


func _is_grassy(t: int) -> bool:
	return t == Tile.GRASS or t == Tile.FLOWER or t == Tile.TREE or t == Tile.TALL


func _water_edge_mask(x: int, y: int) -> int:
	var mask := 0
	if tile_at(Vector2i(x, y - 1)) != Tile.WATER:
		mask |= 1
	if tile_at(Vector2i(x + 1, y)) != Tile.WATER:
		mask |= 2
	if tile_at(Vector2i(x, y + 1)) != Tile.WATER:
		mask |= 4
	if tile_at(Vector2i(x - 1, y)) != Tile.WATER:
		mask |= 8
	return mask


func _roof_col(x: int, y: int) -> int:
	var left_is_roof := tile_at(Vector2i(x - 1, y)) == Tile.ROOF
	var right_is_roof := tile_at(Vector2i(x + 1, y)) == Tile.ROOF
	if not left_is_roof:
		return 0
	if not right_is_roof:
		return 2
	if tile_at(Vector2i(x + 2, y)) != Tile.ROOF and tile_at(Vector2i(x, y - 1)) != Tile.ROOF:
		return 3
	return 1


## Lueur d'une fenêtre ou d'une porte, dans une des couleurs « lights » de la carte.
func _add_glow(world_pos: Vector2, radius: float, seed_value: int) -> void:
	if _glow_tex == null:
		var grad := Gradient.new()
		grad.colors = PackedColorArray([Color(1.0, 1.0, 1.0, 0.75), Color(1.0, 1.0, 1.0, 0.0)])
		_glow_tex = GradientTexture2D.new()
		_glow_tex.gradient = grad
		_glow_tex.fill = GradientTexture2D.FILL_RADIAL
		_glow_tex.fill_from = Vector2(0.5, 0.5)
		_glow_tex.fill_to = Vector2(0.5, 0.0)
		_glow_tex.width = 48
		_glow_tex.height = 48
	if _glow_mat == null:
		_glow_mat = CanvasItemMaterial.new()
		_glow_mat.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	var s := Sprite2D.new()
	s.texture = _glow_tex
	s.position = world_pos
	s.scale = Vector2.ONE * (radius / 24.0)
	s.z_index = 2
	s.material = _glow_mat
	var lights: Array = data.get("lights", DEFAULT_LIGHTS)
	s.modulate = Color(Color(str(lights[seed_value % lights.size()])), 0.34)
	add_child(s)
	_glow_nodes.append(s)


func _build_ambient_fx() -> void:
	# Étincelles des parasites traversés (réserve fixe : zéro allocation pendant le jeu)
	for i in 4:
		var p := CPUParticles2D.new()
		p.emitting = false
		p.one_shot = true
		p.explosiveness = 0.9
		p.amount = 6
		p.lifetime = 0.42
		p.direction = Vector2(0, -1)
		p.spread = 85.0
		p.gravity = Vector2(0, 95)
		p.initial_velocity_min = 18.0
		p.initial_velocity_max = 36.0
		p.scale_amount_min = 1.6
		p.scale_amount_max = 2.8
		p.color = Color("#7df2ff")
		p.z_index = 2
		add_child(p)
		_rustle_pool.append(p)

	# Vapeur des toits équipés (climatisation, cheminée)
	for y in map_height if bool(data.get("steam", false)) else 0:
		for x in map_width:
			if tile_at(Vector2i(x, y)) == Tile.ROOF and _roof_col(x, y) == 3 and tile_at(Vector2i(x, y - 1)) != Tile.ROOF:
				var smoke := CPUParticles2D.new()
				smoke.position = Vector2(x * TILE + 17, y * TILE + 4)
				smoke.amount = 8
				smoke.lifetime = 2.2
				smoke.direction = Vector2(0.45, -1.0)
				smoke.spread = 22.0
				smoke.gravity = Vector2(4, -6)
				smoke.initial_velocity_min = 9.0
				smoke.initial_velocity_max = 15.0
				smoke.scale_amount_min = 2.5
				smoke.scale_amount_max = 5.5
				smoke.color = Color(0.95, 0.92, 0.88, 0.32)
				smoke.z_index = 4
				add_child(smoke)

	# Poussières lumineuses focalisées autour du champ de vision
	_motes = CPUParticles2D.new()
	_motes.position = Vector2(float(map_width) * 0.25 * float(TILE), float(map_height) * 0.25 * float(TILE))
	_motes.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
	_motes.emission_rect_extents = Vector2(240.0, 145.0)
	_motes.amount = 22
	_motes.lifetime = 3.6
	_motes.preprocess = 1.5
	_motes.direction = Vector2(0.6, -0.35)
	_motes.spread = 65.0
	_motes.gravity = Vector2(0, -1.5)
	_motes.initial_velocity_min = 4.0
	_motes.initial_velocity_max = 11.0
	_motes.scale_amount_min = 1.3
	_motes.scale_amount_max = 2.4
	_motes.color = Color(Color(str(data.get("motes", "#fff0ad"))), 0.48)
	_motes.z_index = 4
	add_child(_motes)

	# Petits papillons sur les massifs de fleurs
	var flower_colors := [Color("#fff3a8"), Color("#ffa8c8"), Color("#9cd8ff")]
	for y in map_height if bool(data.get("butterflies", false)) else 0:
		for x in map_width:
			if tile_at(Vector2i(x, y)) == Tile.FLOWER and _hash(x, y) % 4 == 0 and _butterflies.size() < 7:
				var idx := _butterflies.size()
				_butterflies.append({
					"anchor": Vector2(float(x) + 0.5, float(y) + 0.4) * float(TILE),
					"phase": float(idx) * 1.37,
					"speed": 1.1 + float(idx % 3) * 0.25,
					"color": flower_colors[idx % flower_colors.size()],
				})
	if not _butterflies.is_empty():
		_butterfly_canvas = Node2D.new()
		_butterfly_canvas.name = "Butterflies"
		_butterfly_canvas.z_index = 4
		_butterfly_canvas.draw.connect(_draw_butterflies)
		add_child(_butterfly_canvas)


func _draw_butterflies() -> void:
	if _butterfly_canvas == null:
		return
	for b: Dictionary in _butterflies:
		var anchor: Vector2 = b["anchor"]
		var ph: float = float(b["phase"])
		var sp: float = float(b["speed"])
		var col: Color = b["color"]
		var t := _glow_time * sp + ph
		var pos := anchor + Vector2(sin(t * 1.7) * 18.0, cos(t * 2.3) * 10.0 - 4.0)
		var wing := 1.2 + absf(sin(_glow_time * 13.0 + ph)) * 2.3
		_butterfly_canvas.draw_rect(Rect2(pos + Vector2(-wing, -1.2), Vector2(wing, 2.4)), col)
		_butterfly_canvas.draw_rect(Rect2(pos + Vector2(0.5, -1.2), Vector2(wing, 2.4)), col)
		_butterfly_canvas.draw_rect(Rect2(pos + Vector2(-0.5, -1.5), Vector2(1.0, 3.0)), Color("#3a281c"))


func _hash(x: int, y: int) -> int:
	return absi((x * 73856093) ^ (y * 19349663))
