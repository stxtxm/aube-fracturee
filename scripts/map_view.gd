extends Node2D

# Dessine la carte fixe, tuile par tuile, sans aucune texture externe.

const TILE := 32

enum Tile { GRASS, TALL, PATH, WATER, TREE, FLOWER, WALL, ROOF, DOOR, SIGN, SAND }

const GRASS := Color("#7cc96a")
const GRASS_ALT := Color("#74c063")
const GRASS_DARK := Color("#5aa64e")
const TALL := Color("#3f8f4a")
const TALL_DARK := Color("#2f7038")
const BLADE := Color("#66b95f")
const PATH := Color("#dcc28b")
const PATH_ALT := Color("#d3b980")
const PEBBLE := Color("#bfa267")
const WATER := Color("#4f9fd8")
const WATER_DARK := Color("#3d86bd")
const WATER_LIGHT := Color("#9ad6f2")
const SAND := Color("#e9d7a6")
const SAND_DOT := Color("#d3bd85")
const TRUNK := Color("#7a5232")
const CANOPY := Color("#3f8d4f")
const CANOPY_DARK := Color("#2f6f3d")
const CANOPY_LIGHT := Color("#5cb45f")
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
const FLOWER_COLORS := [Color("#f2e05c"), Color("#f8f3e6"), Color("#e88ab5"), Color("#e8705f")]
const GOLD_DOT := Color("#e8c65a")

var tiles: Array = []
var map_width := 0
var map_height := 0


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
    queue_redraw()


func tile_at(cell: Vector2i) -> int:
    if cell.x < 0 or cell.y < 0 or cell.x >= map_width or cell.y >= map_height:
        return Tile.TREE
    var row: PackedByteArray = tiles[cell.y]
    return int(row[cell.x])


func _draw() -> void:
    for y in map_height:
        var row: PackedByteArray = tiles[y]
        for x in map_width:
            _draw_tile(x, y, int(row[x]))


func _draw_tile(x: int, y: int, tile: int) -> void:
    var p := Vector2(x * TILE, y * TILE)
    var rect := Rect2(p, Vector2(TILE, TILE))
    match tile:
        Tile.TREE:
            _draw_grass(p, rect, x, y)
            draw_rect(Rect2(p + Vector2(13, 19), Vector2(6, 12)), TRUNK)
            draw_circle(p + Vector2(16, 13), 13.0, CANOPY_DARK)
            draw_circle(p + Vector2(10, 14), 9.0, CANOPY)
            draw_circle(p + Vector2(22, 14), 9.0, CANOPY)
            draw_circle(p + Vector2(16, 8), 10.0, CANOPY_LIGHT)
        Tile.TALL:
            draw_rect(rect, TALL)
            for i in 4:
                var bx := p.x + 4.0 + float(i) * 7.0
                var lean := float((_hash(x * 7 + i, y) % 5) - 2) * 0.8
                draw_line(Vector2(bx, p.y + 28), Vector2(bx + lean, p.y + 10), BLADE, 2.0)
                draw_line(Vector2(bx + 3.0, p.y + 28), Vector2(bx + 3.0 + lean, p.y + 14), TALL_DARK, 2.0)
            draw_rect(Rect2(p + Vector2(0, 27), Vector2(TILE, 5)), TALL_DARK)
        Tile.PATH:
            draw_rect(rect, PATH if (x + y) % 2 == 0 else PATH_ALT)
            var ph := _hash(x, y)
            draw_circle(p + Vector2(7 + ph % 14, 9 + ph % 12), 1.6, PEBBLE)
            draw_circle(p + Vector2(18 + ph % 9, 22 - ph % 7), 1.3, PEBBLE)
        Tile.WATER:
            draw_rect(rect, WATER)
            var wy := p.y + 9 + float(_hash(x, y) % 12)
            draw_line(Vector2(p.x + 4, wy), Vector2(p.x + 19, wy), WATER_LIGHT, 2.0)
            draw_line(Vector2(p.x + 12, wy + 8), Vector2(p.x + 28, wy + 8), WATER_DARK, 2.0)
        Tile.SAND:
            draw_rect(rect, SAND)
            var sh := _hash(x, y)
            draw_circle(p + Vector2(6 + sh % 18, 8 + sh % 16), 1.4, SAND_DOT)
            draw_circle(p + Vector2(20 - sh % 12, 20 + sh % 8), 1.2, SAND_DOT)
        Tile.WALL:
            draw_rect(rect, WALL)
            draw_rect(Rect2(p + Vector2(0, 20), Vector2(TILE, 2)), WALL_DARK)
            draw_rect(Rect2(p + Vector2(0, 30), Vector2(TILE, 2)), WALL_DARK)
            if x % 2 == 0:
                draw_rect(Rect2(p + Vector2(7, 6), Vector2(16, 12)), WALL_DARK)
                draw_rect(Rect2(p + Vector2(8, 7), Vector2(14, 10)), GLASS)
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
            var base := p + Vector2(9 + fh % 13, 12 + fh % 11)
            draw_line(base + Vector2(0, 10), base + Vector2(0, 2), GRASS_DARK, 2.0)
            draw_circle(base + Vector2(-3, 0), 3.0, color)
            draw_circle(base + Vector2(3, 0), 3.0, color)
            draw_circle(base + Vector2(0, -3), 3.0, color)
            draw_circle(base, 2.4, Color("#f2c14e"))
        _:
            _draw_grass(p, rect, x, y)


func _draw_grass(p: Vector2, rect: Rect2, x: int, y: int) -> void:
    draw_rect(rect, GRASS if (x + y) % 2 == 0 else GRASS_ALT)
    var h := _hash(x, y)
    if h % 3 != 0:
        var a := Vector2(p.x + 5.0 + float(h % 9), p.y + 20.0 + float(h % 5))
        draw_line(a, a + Vector2(-1, -4), GRASS_DARK, 2.0)
        draw_line(a + Vector2(4, 1), a + Vector2(4, -3), GRASS_DARK, 2.0)


func _hash(x: int, y: int) -> int:
    return absi((x * 73856093) ^ (y * 19349663))
