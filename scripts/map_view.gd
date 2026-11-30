extends Node2D

# Dessine la carte fixe, tuile par tuile, avec animations légères façon JRPG.

const TILE := 32

enum Tile { GRASS, TALL, PATH, WATER, TREE, FLOWER, WALL, ROOF, DOOR, SIGN, SAND }

const GRASS := Color("#7cc96a")
const GRASS_ALT := Color("#74c063")
const GRASS_DARK := Color("#5aa64e")
const GRASS_LIGHT := Color("#8fd97c")
const TALL := Color("#3f8f4a")
const TALL_DARK := Color("#2f7038")
const BLADE := Color("#66b95f")
const BLADE_LIGHT := Color("#8ed882")
const PATH := Color("#dcc28b")
const PATH_ALT := Color("#d3b980")
const PEBBLE := Color("#bfa267")
const WATER := Color("#4f9fd8")
const WATER_DARK := Color("#3d86bd")
const WATER_LIGHT := Color("#9ad6f2")
const WATER_FOAM := Color(0.88, 0.96, 1.0, 0.55)
const SAND := Color("#e9d7a6")
const SAND_DOT := Color("#d3bd85")
const TRUNK := Color("#7a5232")
const TRUNK_DARK := Color("#5e3d24")
const CANOPY := Color("#3f8d4f")
const CANOPY_DARK := Color("#2f6f3d")
const CANOPY_LIGHT := Color("#5cb45f")
const CANOPY_HIGHLIGHT := Color("#7dca78")
const WALL := Color("#f0e2c4")
const WALL_DARK := Color("#d8c5a0")
const ROOF := Color("#c95d4e")
const ROOF_DARK := Color("#a8463c")
const ROOF_LIGHT := Color("#e07a63")
const DOOR := Color("#8a5a33")
const DOOR_DARK := Color("#6b4426")
const SIGN_BOARD := Color("#c79a5b")
const SIGN_DARK := Color("#7d5a35")
const GLASS := Color("#8fd0ef")
const FLOWER_COLORS := [Color("#f2e05c"), Color("#f8f3e6"), Color("#e88ab5"), Color("#e8705f"), Color("#a8d8ff")]
const GOLD_DOT := Color("#e8c65a")

var tiles: Array = []
var map_width := 0
var map_height := 0
var _time := 0.0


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
	set_process(true)
	queue_redraw()


func tile_at(cell: Vector2i) -> int:
	if cell.x < 0 or cell.y < 0 or cell.x >= map_width or cell.y >= map_height:
		return Tile.TREE
	var row: PackedByteArray = tiles[cell.y]
	return int(row[cell.x])


func _process(delta: float) -> void:
	_time += delta
	queue_redraw()


func _draw() -> void:
	for y in map_height:
		var row: PackedByteArray = tiles[y]
		for x in map_width:
			_draw_tile(x, y, int(row[x]))


func _draw_tile(x: int, y: int, tile: int) -> void:
	var p := Vector2(x * TILE, y * TILE)
	var rect := Rect2(p, Vector2(TILE, TILE))
	var h := _hash(x, y)
	match tile:
		Tile.TREE:
			_draw_grass(p, rect, x, y)
			# Ombre au sol
			draw_colored_polygon(_ellipse(p + Vector2(16, 26), 12.0, 4.0), Color(0.08, 0.18, 0.06, 0.22))
			draw_rect(Rect2(p + Vector2(13, 19), Vector2(6, 12)), TRUNK)
			draw_rect(Rect2(p + Vector2(13, 19), Vector2(2, 12)), TRUNK_DARK)
			draw_circle(p + Vector2(16, 13), 13.5, CANOPY_DARK)
			draw_circle(p + Vector2(10, 14), 9.5, CANOPY)
			draw_circle(p + Vector2(22, 14), 9.5, CANOPY)
			draw_circle(p + Vector2(16, 8), 10.5, CANOPY_LIGHT)
			draw_circle(p + Vector2(13, 6), 4.5, CANOPY_HIGHLIGHT)
			# Petite animation de lumière
			var shimmer := 0.5 + 0.5 * sin(_time * 1.3 + float(h % 20) * 0.4)
			draw_circle(p + Vector2(19, 11), 2.2, Color(1, 1, 0.8, 0.08 + shimmer * 0.08))
		Tile.TALL:
			draw_rect(rect, TALL)
			draw_rect(Rect2(p + Vector2(0, 26), Vector2(TILE, 6)), TALL_DARK)
			for i in 5:
				var bx := p.x + 3.0 + float(i) * 6.5
				var phase := _time * 2.2 + float(x * 7 + i * 3 + y * 5) * 0.35
				var sway := sin(phase) * 2.2
				var tip_y := p.y + 7.0 + float((h + i) % 3) * 1.5
				var col := BLADE_LIGHT if i % 2 == 0 else BLADE
				draw_line(Vector2(bx, p.y + 30), Vector2(bx + sway, tip_y), col, 2.4)
				draw_line(Vector2(bx + 2.8, p.y + 30), Vector2(bx + 2.8 + sway * 0.8, tip_y + 4.0), TALL_DARK, 1.8)
			# Lueurs discrètes dans les hautes herbes
			var sparkle := sin(_time * 1.8 + float(h % 13)) * 0.5 + 0.5
			if sparkle > 0.82:
				draw_circle(p + Vector2(8.0 + float(h % 16), 12.0 + float(h % 10)), 1.5, Color(1, 1, 0.8, (sparkle - 0.82) * 2.5))
		Tile.PATH:
			draw_rect(rect, PATH if (x + y) % 2 == 0 else PATH_ALT)
			draw_circle(p + Vector2(7 + h % 14, 9 + h % 12), 1.8, PEBBLE)
			draw_circle(p + Vector2(18 + h % 9, 22 - h % 7), 1.4, PEBBLE)
			if h % 5 == 0:
				draw_circle(p + Vector2(12 + h % 8, 6 + h % 6), 1.0, Color(PEBBLE, 0.7))
		Tile.WATER:
			draw_rect(rect, WATER)
			var wave1 := sin(_time * 1.6 + float(x) * 0.8 + float(y) * 0.3) * 3.0
			var wave2 := sin(_time * 1.1 + float(x) * 0.5 - float(y) * 0.4 + 1.7) * 2.5
			var wy1 := p.y + 10.0 + wave1
			var wy2 := p.y + 20.0 + wave2
			draw_line(Vector2(p.x + 2, wy1), Vector2(p.x + 16, wy1 - 1.0), WATER_LIGHT, 2.0)
			draw_line(Vector2(p.x + 14, wy2), Vector2(p.x + 30, wy2 - 1.0), WATER_DARK, 2.0)
			var foam := 0.35 + 0.25 * sin(_time * 2.0 + float(h % 17))
			draw_line(Vector2(p.x + 5, wy1 + 4.0), Vector2(p.x + 11, wy1 + 4.0), Color(WATER_FOAM.r, WATER_FOAM.g, WATER_FOAM.b, foam), 1.5)
		Tile.SAND:
			draw_rect(rect, SAND)
			draw_circle(p + Vector2(6 + h % 18, 8 + h % 16), 1.4, SAND_DOT)
			draw_circle(p + Vector2(20 - h % 12, 20 + h % 8), 1.2, SAND_DOT)
			draw_circle(p + Vector2(14 + h % 7, 14 - h % 5), 0.9, Color(SAND_DOT, 0.6))
		Tile.WALL:
			draw_rect(rect, WALL)
			draw_rect(Rect2(p + Vector2(0, 20), Vector2(TILE, 2)), WALL_DARK)
			draw_rect(Rect2(p + Vector2(0, 30), Vector2(TILE, 2)), WALL_DARK)
			if x % 2 == 0:
				draw_rect(Rect2(p + Vector2(7, 6), Vector2(16, 12)), WALL_DARK)
				draw_rect(Rect2(p + Vector2(8, 7), Vector2(14, 10)), GLASS)
				var glow := 0.08 + 0.06 * sin(_time * 0.8 + float(x + y) * 0.2)
				draw_rect(Rect2(p + Vector2(8, 7), Vector2(14, 10)), Color(1.0, 0.95, 0.75, glow))
				draw_line(p + Vector2(15, 7), p + Vector2(15, 17), WALL_DARK, 1.0)
		Tile.ROOF:
			draw_rect(rect, ROOF)
			draw_rect(Rect2(p + Vector2(0, 0), Vector2(TILE, 6)), ROOF_LIGHT)
			draw_rect(Rect2(p + Vector2(0, 10), Vector2(TILE, 2)), ROOF_DARK)
			draw_rect(Rect2(p + Vector2(0, 21), Vector2(TILE, 2)), ROOF_DARK)
			draw_rect(Rect2(p + Vector2(0, 30), Vector2(TILE, 2)), ROOF_DARK)
		Tile.DOOR:
			draw_rect(rect, WALL)
			draw_rect(Rect2(p + Vector2(5, 8), Vector2(22, 24)), DOOR_DARK)
			draw_rect(Rect2(p + Vector2(7, 10), Vector2(18, 22)), DOOR)
			draw_rect(Rect2(p + Vector2(9, 14), Vector2(14, 2)), DOOR_DARK)
			draw_circle(p + Vector2(21, 22), 1.8, GOLD_DOT)
			var knob_glow := 0.4 + 0.4 * sin(_time * 2.5)
			draw_circle(p + Vector2(21, 22), 3.2, Color(GOLD_DOT, 0.12 * knob_glow))
		Tile.SIGN:
			_draw_grass(p, rect, x, y)
			draw_rect(Rect2(p + Vector2(14, 19), Vector2(4, 11)), SIGN_DARK)
			draw_rect(Rect2(p + Vector2(5, 7), Vector2(22, 14)), SIGN_DARK)
			draw_rect(Rect2(p + Vector2(7, 9), Vector2(18, 10)), SIGN_BOARD)
			draw_line(p + Vector2(10, 12), p + Vector2(22, 12), SIGN_DARK, 1.5)
			draw_line(p + Vector2(10, 15), p + Vector2(18, 15), SIGN_DARK, 1.5)
		Tile.FLOWER:
			_draw_grass(p, rect, x, y)
			var fh := _hash(x * 3, y * 5)
			var color: Color = FLOWER_COLORS[fh % FLOWER_COLORS.size()]
			var sway := sin(_time * 1.8 + float(fh % 11) * 0.7) * 1.5
			var base := p + Vector2(9.0 + float(fh % 13), 12.0 + float(fh % 11))
			draw_line(base + Vector2(0, 10), base + Vector2(sway * 0.4, 2), GRASS_DARK, 2.0)
			var petal_center := base + Vector2(sway, 0)
			draw_circle(petal_center + Vector2(-3, 0), 3.0, color)
			draw_circle(petal_center + Vector2(3, 0), 3.0, color)
			draw_circle(petal_center + Vector2(0, -3), 3.0, color)
			draw_circle(petal_center, 2.4, Color("#f2c14e"))
		_:
			_draw_grass(p, rect, x, y)


func _draw_grass(p: Vector2, rect: Rect2, x: int, y: int) -> void:
	var base := GRASS if (x + y) % 2 == 0 else GRASS_ALT
	draw_rect(rect, base)
	var h := _hash(x, y)
	if h % 3 != 0:
		var a := Vector2(p.x + 5.0 + float(h % 9), p.y + 20.0 + float(h % 5))
		var sway := sin(_time * 1.5 + float(h % 9) * 0.5) * 0.6
		draw_line(a, a + Vector2(-1 + sway, -4), GRASS_DARK, 1.8)
		draw_line(a + Vector2(4, 1), a + Vector2(4 + sway, -3), GRASS_DARK, 1.8)
	if h % 7 == 0:
		draw_circle(p + Vector2(10.0 + float(h % 12), 8.0 + float(h % 14)), 1.2, Color(GRASS_LIGHT, 0.45))


func _hash(x: int, y: int) -> int:
	return absi((x * 73856093) ^ (y * 19349663))


func _ellipse(center: Vector2, rx: float, ry: float) -> PackedVector2Array:
	var pts := PackedVector2Array()
	for i in 18:
		var a := TAU * float(i) / 18.0
		pts.append(center + Vector2(cos(a) * rx, sin(a) * ry))
	return pts
