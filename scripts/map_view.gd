extends Node2D

# Rendu de la carte par TileMapLayer GPU, shaders vent/eau légers et ambiance d'aube.

const TILE := 32

enum Tile { GRASS, TALL, PATH, WATER, TREE, FLOWER, WALL, ROOF, DOOR, SIGN, SAND }

const TILESET_TEX := preload("res://assets/tileset.png")
const TREES_TEX := preload("res://assets/trees.png")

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
var map_width := 0
var map_height := 0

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


static func tile_from_char(ch: String) -> int:
	match ch:
		",":
			return Tile.TALL
		"=":
			return Tile.PATH
		"~":
			return Tile.WATER
		"#":
			return Tile.TREE
		"*":
			return Tile.FLOWER
		"H":
			return Tile.WALL
		"R":
			return Tile.ROOF
		"D":
			return Tile.DOOR
		"S":
			return Tile.SIGN
		"s":
			return Tile.SAND
		_:
			return Tile.GRASS


static func solid(tile: int) -> bool:
	return tile == Tile.TREE or tile == Tile.WATER or tile == Tile.WALL or tile == Tile.ROOF or tile == Tile.SIGN


func setup(grid: Array, w: int, h: int) -> void:
	tiles = grid
	map_width = w
	map_height = h
	_clear_layers()
	_build_layers()
	_populate_layers()
	_build_ambient_fx()
	set_process(true)


func tile_at(cell: Vector2i) -> int:
	if cell.x < 0 or cell.y < 0 or cell.x >= map_width or cell.y >= map_height:
		return Tile.TREE
	var row: PackedByteArray = tiles[cell.y]
	return int(row[cell.x])


func trigger_grass_rustle(cell: Vector2i) -> void:
	if _rustle_pool.is_empty():
		return
	var p: CPUParticles2D = _rustle_pool[_rustle_index]
	_rustle_index = (_rustle_index + 1) % _rustle_pool.size()
	p.position = Vector2(float(cell.x) + 0.5, float(cell.y) + 0.65) * float(TILE)
	p.restart()
	p.emitting = true


func _process(delta: float) -> void:
	if _glow_nodes.is_empty():
		set_process(false)
		return
	_glow_time += delta
	var pulse := 0.86 + 0.14 * sin(_glow_time * 2.6)
	for g: Sprite2D in _glow_nodes:
		if is_instance_valid(g):
			g.modulate.a = 0.34 * pulse
			g.scale = Vector2.ONE * (0.95 + 0.08 * pulse)


func _clear_layers() -> void:
	for child in get_children():
		child.queue_free()
	_rustle_pool.clear()
	_glow_nodes.clear()
	_motes = null


func _build_layers() -> void:
	var world_ts := _create_world_tileset()
	var tree_ts := _create_tree_tileset()

	_ground_layer = TileMapLayer.new()
	_ground_layer.name = "GroundLayer"
	_ground_layer.tile_set = world_ts
	_ground_layer.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_ground_layer.z_index = -2
	add_child(_ground_layer)

	_water_layer = TileMapLayer.new()
	_water_layer.name = "WaterLayer"
	_water_layer.tile_set = world_ts
	_water_layer.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_water_layer.z_index = -1
	var water_mat := ShaderMaterial.new()
	var water_shader := Shader.new()
	water_shader.code = WATER_FRAG_SHADER
	water_mat.shader = water_shader
	water_mat.set_shader_parameter("frame_step_v", float(TILE) / float(TILESET_TEX.get_height()))
	_water_layer.material = water_mat
	add_child(_water_layer)

	_tall_grass_layer = TileMapLayer.new()
	_tall_grass_layer.name = "TallGrassLayer"
	_tall_grass_layer.tile_set = world_ts
	_tall_grass_layer.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_tall_grass_layer.z_index = 0
	var sway_mat := ShaderMaterial.new()
	var sway_shader := Shader.new()
	sway_shader.code = SWAY_SHADER_CODE
	sway_mat.shader = sway_shader
	sway_mat.set_shader_parameter("amplitude", 1.1)
	sway_mat.set_shader_parameter("speed", 2.2)
	_tall_grass_layer.material = sway_mat
	add_child(_tall_grass_layer)

	_tree_base_layer = TileMapLayer.new()
	_tree_base_layer.name = "TreeBaseLayer"
	_tree_base_layer.tile_set = tree_ts
	_tree_base_layer.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_tree_base_layer.z_index = 0
	add_child(_tree_base_layer)

	_tree_top_layer = TileMapLayer.new()
	_tree_top_layer.name = "TreeTopLayer"
	_tree_top_layer.tile_set = tree_ts
	_tree_top_layer.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_tree_top_layer.z_index = 3
	var tree_sway_mat := ShaderMaterial.new()
	tree_sway_mat.shader = sway_shader
	tree_sway_mat.set_shader_parameter("amplitude", 0.75)
	tree_sway_mat.set_shader_parameter("speed", 1.4)
	_tree_top_layer.material = tree_sway_mat
	add_child(_tree_top_layer)

	_building_top_layer = TileMapLayer.new()
	_building_top_layer.name = "BuildingTopLayer"
	_building_top_layer.tile_set = world_ts
	_building_top_layer.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_building_top_layer.z_index = 3
	add_child(_building_top_layer)


func _create_world_tileset() -> TileSet:
	var ts := TileSet.new()
	ts.tile_size = Vector2i(TILE, TILE)
	var src := TileSetAtlasSource.new()
	src.texture = TILESET_TEX
	src.texture_region_size = Vector2i(TILE, TILE)
	var cols := int(TILESET_TEX.get_width() / TILE)
	var rows := int(TILESET_TEX.get_height() / TILE)
	for r in rows:
		for c in cols:
			src.create_tile(Vector2i(c, r))
	ts.add_source(src, 0)
	return ts


func _create_tree_tileset() -> TileSet:
	var ts := TileSet.new()
	ts.tile_size = Vector2i(TILE, TILE)
	var src := TileSetAtlasSource.new()
	src.texture = TREES_TEX
	src.texture_region_size = Vector2i(48, 28)
	var variants := maxi(1, int(TREES_TEX.get_width() / 48))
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
	var tree_variants := maxi(1, int(TREES_TEX.get_width() / 48))
	for y in map_height:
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
					if is_upper_wall:
						var wcol := 5 if (x % 2 == 0) else 4
						_ground_layer.set_cell(cell, 0, Vector2i(wcol, 7))
					else:
						var wcol := 5 if (x % 2 == 0) else 4
						_ground_layer.set_cell(cell, 0, Vector2i(wcol, 6))
						if wcol == 5:
							_add_warm_glow(Vector2(x * TILE + 16, y * TILE + 14), 26.0)
				Tile.DOOR:
					_ground_layer.set_cell(cell, 0, Vector2i(6, 6))
					_add_warm_glow(Vector2(x * TILE + 5, y * TILE + 12), 28.0)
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


func _add_warm_glow(world_pos: Vector2, radius: float) -> void:
	if _glow_tex == null:
		var grad := Gradient.new()
		grad.colors = PackedColorArray([Color(1.0, 0.82, 0.42, 0.75), Color(1.0, 0.72, 0.25, 0.0)])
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
	s.modulate.a = 0.34
	add_child(s)
	_glow_nodes.append(s)


func _build_ambient_fx() -> void:
	# Pool de particules pour froissement d'herbes hautes (zéro allocation pendant le jeu)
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
		p.color = Color("#8be06e")
		p.z_index = 2
		add_child(p)
		_rustle_pool.append(p)

	# Fumée de cheminée si un toit avec cheminée est présent
	for y in map_height:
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

	# Lucioles / pollens d'aube flottants sur la carte
	var mw := float(map_width * TILE)
	var mh := float(map_height * TILE)
	_motes = CPUParticles2D.new()
	_motes.position = Vector2(mw * 0.5, mh * 0.5)
	_motes.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
	_motes.emission_rect_extents = Vector2(mw * 0.45, mh * 0.45)
	_motes.amount = 36
	_motes.lifetime = 4.5
	_motes.preprocess = 2.0
	_motes.direction = Vector2(0.6, -0.35)
	_motes.spread = 65.0
	_motes.gravity = Vector2(0, -1.5)
	_motes.initial_velocity_min = 4.0
	_motes.initial_velocity_max = 11.0
	_motes.scale_amount_min = 1.4
	_motes.scale_amount_max = 2.6
	_motes.color = Color(1.0, 0.94, 0.68, 0.45)
	_motes.z_index = 4
	add_child(_motes)


func _hash(x: int, y: int) -> int:
	return absi((x * 73856093) ^ (y * 19349663))
