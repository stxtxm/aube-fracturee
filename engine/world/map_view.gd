extends Node2D
## Rendu d'une carte : image peinte d'avance, chargée par morceaux autour de la caméra,
## eau qui bouge, obstacles et poussières lumineuses. Ne connaît rien du gameplay : voir world.gd.

const Prop = preload("res://engine/world/prop.gd")
const TILE := 32
## Rangées peintes au-delà du haut et du bas, là où la caméra dépasse (world.gd › _frame_camera).
const OVERSCAN := 6
## Morceau d'image : côté en cases, pixels par case (contrat avec tools/art/maps.py et finish.py).
const CHUNK := 16
const PIXELS := 96.0
const IMAGE := "res://assets/maps/%s/%d_%d.webp"
## Obstacles hauts, en variantes côte à côte : images de 2×3 cases, avec un quart de case sous le pied.
const OBSTACLES := "res://assets/maps/%s_trees.webp"
const FOOT := 0.25
## Distance à la vue, en pixels de décor : au-delà de `NEAR` rien n'est demandé, au-delà de `FAR` on oublie.
const NEAR := 8.0 * TILE
const FAR := 20.0 * TILE

enum Tile { GRASS, TALL, PATH, WATER, TREE, FLOWER, WALL, ROOF, DOOR, SIGN, SAND }
## Nom de chaque tuile (index = valeur de Tile), utilisé par la légende des cartes JSON.
const TILE_NAMES := ["grass", "tall", "path", "water", "tree", "flower", "wall", "roof", "door", "sign", "sand"]

## L'eau ondule et scintille : le masque dit où elle est (une case = un pixel, bords fondus).
const WATER_SHADER := """
shader_type canvas_item;

uniform sampler2D mask : filter_linear, repeat_disable;
uniform vec2 cells;
uniform float above;
varying vec2 at;
varying vec4 tint;

void vertex() {
	at = (MODEL_MATRIX * vec4(VERTEX, 0.0, 1.0)).xy / 32.0;
	tint = COLOR;
}

void fragment() {
	float water = smoothstep(0.45, 0.95, texture(mask, (at + vec2(0.0, above)) / cells).r);
	vec2 wave = vec2(sin(at.y * 7.0 + TIME * 1.2 + sin(at.x * 2.0 + TIME * 0.7)), sin(at.x * 3.5 - TIME * 0.9));
	vec4 color = texture(TEXTURE, UV + wave * water * 0.0015);
	// Un reflet par petite case, décalé et cadencé au hasard : pas de motif visible.
	vec2 spot = at * vec2(1.3, 2.6) + wave * 0.12;
	float seed = fract(sin(dot(floor(spot), vec2(12.9898, 78.233))) * 43758.5453);
	vec2 off = fract(spot) - 0.5 + (vec2(seed, fract(seed * 17.0)) - 0.5) * 0.5;
	float glint = max(0.0, 1.0 - length(off * vec2(2.4, 6.0))) * pow(max(sin(TIME * (0.5 + seed) + seed * 60.0), 0.0), 3.0);
	color.rgb += water * glint * (color.rgb * 1.5 + vec3(0.06, 0.09, 0.11));
	COLOR = color * tint;
}
"""

var tiles: Array = []
var map_width := 0
var map_height := 0

var _map := ""
## Morceaux d'image : colonne et rangée → Sprite2D (sans texture tant qu'il est loin).
var _chunks: Dictionary = {}
var _asked: Dictionary = {}
var _rustle: CPUParticles2D
var _motes: CPUParticles2D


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


## Chemins des morceaux d'image d'une carte de `w` × `h` cases.
static func images(map: String, w: int, h: int) -> Dictionary:
	var paths := {}
	for y in ceili((h + 2.0 * OVERSCAN) / CHUNK):
		for x in ceili(float(w) / CHUNK):
			paths[Vector2i(x, y)] = IMAGE % [map, x, y]
	return paths


func setup(map: String, grid: Array, w: int, h: int, motes: Color) -> void:
	_map = map
	tiles = grid
	map_width = w
	map_height = h
	var water := _water_material()
	for at: Vector2i in images(map, w, h):
		var sprite := Sprite2D.new()
		sprite.centered = false
		sprite.position = Vector2(at.x * CHUNK, at.y * CHUNK - OVERSCAN) * TILE
		sprite.scale = Vector2.ONE * TILE / PIXELS
		sprite.material = water
		sprite.z_index = -2
		add_child(sprite)
		_chunks[at] = sprite
	_build_particles(motes)


## Tuile d'une case ; hors de la carte, le bord se prolonge.
func tile_at(cell: Vector2i) -> int:
	var row: PackedByteArray = tiles[clampi(cell.y, 0, map_height - 1)]
	return int(row[clampi(cell.x, 0, map_width - 1)])


## Pose conteneurs, colonnes ou arbres dans `parent`, qui les trie avec les personnages.
func place_obstacles(parent: Node2D) -> void:
	var texture: Texture2D = load(OBSTACLES % _map)
	var variants := int(texture.get_width() / (2 * PIXELS))
	for y in range(-OVERSCAN, map_height + OVERSCAN):
		for x in map_width:
			if tile_at(Vector2i(x, y)) != Tile.TREE:
				continue
			var sprite := Sprite2D.new()
			sprite.texture = texture
			sprite.hframes = variants
			sprite.frame = absi((x * 73856093) ^ (y * 19349663)) % variants
			sprite.scale = Vector2.ONE * TILE / PIXELS
			sprite.offset.y = FOOT * PIXELS - texture.get_height() * 0.5
			sprite.position = Vector2((x + 0.5) * TILE, (y + 1) * TILE - 1)
			parent.add_child(sprite)


func trigger_grass_rustle(cell: Vector2i) -> void:
	_rustle.position = Vector2(cell.x + 0.5, cell.y + 0.65) * TILE
	_rustle.restart()


func set_motes_center(world_pos: Vector2) -> void:
	_motes.position = world_pos


func _process(_delta: float) -> void:
	var view := get_viewport().get_canvas_transform().affine_inverse() * get_viewport_rect()
	for at: Vector2i in _chunks:
		var sprite: Sprite2D = _chunks[at]
		var area := Rect2(sprite.position, Vector2.ONE * CHUNK * TILE)
		var path := IMAGE % [_map, at.x, at.y]
		if sprite.texture != null:
			if not view.grow(FAR).intersects(area):
				sprite.texture = null
		elif view.intersects(area) or _asked.has(at) and ResourceLoader.load_threaded_get_status(path) == ResourceLoader.THREAD_LOAD_LOADED:
			# À l'écran : on attend le morceau s'il le faut, plutôt que de montrer un trou.
			sprite.texture = ResourceLoader.load_threaded_get(path) if _asked.erase(at) else load(path)
		elif not _asked.has(at) and view.grow(NEAR).intersects(area):
			_asked[at] = true
			ResourceLoader.load_threaded_request(path)


func _exit_tree() -> void:
	for at: Vector2i in _asked:  # un chargement demandé doit être récupéré, sinon il reste en mémoire
		ResourceLoader.load_threaded_get(IMAGE % [_map, at.x, at.y])
	_asked.clear()


## Matière des cartes qui ont de l'eau ; null pour les autres.
func _water_material() -> ShaderMaterial:
	var rows := map_height + 2 * OVERSCAN
	var mask := Image.create(map_width, rows, false, Image.FORMAT_R8)
	var wet := false
	for y in rows:
		for x in map_width:
			if tile_at(Vector2i(x, y - OVERSCAN)) == Tile.WATER:
				mask.set_pixel(x, y, Color.WHITE)
				wet = true
	if not wet:
		return null
	var material := ShaderMaterial.new()
	material.shader = Shader.new()
	material.shader.code = WATER_SHADER
	material.set_shader_parameter("mask", ImageTexture.create_from_image(mask))
	material.set_shader_parameter("cells", Vector2(map_width, rows))
	material.set_shader_parameter("above", float(OVERSCAN))
	return material


func _build_particles(motes: Color) -> void:
	# Étincelles des plantes d'ombre traversées.
	_rustle = CPUParticles2D.new()
	_rustle.emitting = false
	_rustle.one_shot = true
	_rustle.explosiveness = 0.9
	_rustle.amount = 10
	_rustle.lifetime = 0.5
	_rustle.direction = Vector2.UP
	_rustle.spread = 70.0
	_rustle.gravity = Vector2(0, 60)
	_rustle.initial_velocity_min = 18.0
	_rustle.initial_velocity_max = 40.0
	_rustle.scale_amount_min = 0.05
	_rustle.scale_amount_max = 0.11
	_rustle.texture = Prop.disc()
	_rustle.color = Color("#c79bff")
	_rustle.z_index = 2
	add_child(_rustle)
	# Poussières lumineuses autour du champ de vision.
	_motes = CPUParticles2D.new()
	_motes.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
	_motes.emission_rect_extents = Vector2(300.0, 200.0)
	_motes.amount = 26
	_motes.lifetime = 4.5
	_motes.preprocess = 4.0
	_motes.direction = Vector2(0.6, -0.35)
	_motes.spread = 65.0
	_motes.gravity = Vector2(0, -1.5)
	_motes.initial_velocity_min = 4.0
	_motes.initial_velocity_max = 11.0
	_motes.scale_amount_min = 0.04
	_motes.scale_amount_max = 0.1
	_motes.texture = Prop.disc()
	_motes.color = Color(motes, 0.6)
	_motes.z_index = 4
	add_child(_motes)
